"""按放映顺序恢复 PowerPoint 在跨文件插页时丢失的背景。"""
import os
import posixpath
import shutil
from collections import defaultdict
from pathlib import PurePosixPath
from zipfile import ZIP_DEFLATED, ZipFile

from lxml import etree

P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
CT = "{http://schemas.openxmlformats.org/package/2006/content-types}"


def _read(package, name):
    return etree.fromstring(package.read(name), parser=etree.XMLParser(resolve_entities=False))


def _xml(tree):
    return etree.tostring(tree, xml_declaration=True, encoding="UTF-8", standalone=True)


def _target(part, link):
    return posixpath.normpath(posixpath.join(posixpath.dirname(part), link)).lstrip("/")


def _rels(part):
    return posixpath.join(posixpath.dirname(part), "_rels", posixpath.basename(part) + ".rels")


def _slides(package):
    # slide1.xml 不一定排在第一页，排序和删除后尤其如此。
    part = "ppt/presentation.xml"
    links = {rel.get("Id"): rel.get("Target") for rel in _read(package, _rels(part))}
    return [
        _target(part, links[slide.get(R + "id")])
        for slide in _read(package, part).find(P + "sldIdLst")
    ]


def _copy_images(bg, source, src_part, target, dest_part, changes, content_types):
    references = [(node, key) for node in bg.iter() for key in node.attrib if key.startswith(R)]
    if not references:
        return True
    links = {rel.get("Id"): rel for rel in _read(source, _rels(src_part))}
    dest_links = _read(target, _rels(dest_part))
    ids = {rel.get("Id") for rel in dest_links}
    src_types = _read(source, "[Content_Types].xml")
    for node, key in references:
        rel = links.get(node.get(key))
        if rel is None or rel.get("TargetMode") == "External" or not rel.get("Type", "").endswith("/image"):
            return False
        media = _target(src_part, rel.get("Target"))
        suffix = PurePosixPath(media).suffix.lower()
        mime = next((item.get("ContentType") for item in src_types
                     if item.get("PartName") == "/" + media
                     or item.get("Extension", "").lower() == suffix[1:]), None)
        if not mime or not mime.startswith("image/"):
            return False
        index = len(changes) + 1
        name = f"ppt/media/background{index}{suffix}"
        while name in target.NameToInfo or name in changes:
            index += 1
            name = f"ppt/media/background{index}{suffix}"
        changes[name] = source.read(media)
        etree.SubElement(content_types, CT + "Override", PartName="/" + name, ContentType=mime)
        rid = f"rId{index}"
        while rid in ids:
            index += 1
            rid = f"rId{index}"
        ids.add(rid)
        node.set(key, rid)
        etree.SubElement(dest_links, REL + "Relationship", Id=rid, Type=rel.get("Type"),
                         Target=posixpath.relpath(name, posixpath.dirname(dest_part)))
    changes[_rels(dest_part)] = _xml(dest_links)
    return True


def restore_slide_backgrounds(merged_path: str, replacements: list):
    by_source = defaultdict(list)
    for dest_page, path, src_page in replacements:
        by_source[path].append((dest_page, src_page))

    changes = {}
    temp = merged_path + ".tmp"
    with ZipFile(merged_path) as target:
        dest_slides = _slides(target)
        content_types = _read(target, "[Content_Types].xml")
        for path, pairs in by_source.items():
            with ZipFile(path) as source:
                src_slides = _slides(source)
                for dest_page, src_page in pairs:
                    src_part = src_slides[src_page - 1]
                    dest_part = dest_slides[dest_page - 1]
                    bg = _read(source, src_part).find(P + "cSld/" + P + "bg")
                    if bg is None:
                        continue
                    if not _copy_images(bg, source, src_part, target, dest_part, changes, content_types):
                        continue
                    slide = _read(target, dest_part)
                    content = slide.find(P + "cSld")
                    old = content.find(P + "bg")
                    if old is not None:
                        content.remove(old)
                    content.insert(0, bg)
                    changes[dest_part] = _xml(slide)
        if not changes:
            return

        changes["[Content_Types].xml"] = _xml(content_types)
        with ZipFile(temp, "w", ZIP_DEFLATED) as output:
            for entry in target.infolist():
                if entry.filename not in changes:
                    with target.open(entry) as src, output.open(entry.filename, "w") as dst:
                        shutil.copyfileobj(src, dst, 1024 * 1024)
            for name, data in changes.items():
                output.writestr(name, data)
    os.replace(temp, merged_path)
