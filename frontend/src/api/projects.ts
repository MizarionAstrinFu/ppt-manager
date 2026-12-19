import api from './client'

export interface Project {
  id: number
  name: string
  description: string
  owner_id: number
  current_version_id: number | null
  invite_code: string | null
  created_at: string
  updated_at: string
  owner_name: string | null
}

export interface Member {
  id: number
  user_id: number
  username: string
  role: string
  joined_at: string
}

export const projectApi = {
  list() {
    return api.get<Project[]>('/api/projects')
  },

  get(id: number) {
    return api.get<Project>(`/api/projects/${id}`)
  },

  create(formData: FormData, onProgress?: (percent: number) => void) {
    return api.post<Project>('/api/projects', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: (e) => {
        if (e.total && onProgress) onProgress(Math.round((e.loaded / e.total) * 100))
      },
    })
  },

  join(inviteCode: string) {
    return api.post<Project>('/api/projects/join', { invite_code: inviteCode })
  },

  remove(projectId: number) {
    return api.delete(`/api/projects/${projectId}`)
  },

  getMembers(projectId: number) {
    return api.get<Member[]>(`/api/projects/${projectId}/members`)
  },

  addMember(projectId: number, username: string) {
    return api.post<Member>(`/api/projects/${projectId}/members`, null, { params: { username } })
  },

  removeMember(projectId: number, userId: number) {
    return api.delete(`/api/projects/${projectId}/members/${userId}`)
  },

  downloadBase(projectId: number, onProgress?: (percent: number) => void) {
    return api.get(`/api/projects/${projectId}/base/download`, {
      responseType: 'blob',
      onDownloadProgress: (e) => {
        if (e.total && onProgress) onProgress(Math.round((e.loaded / e.total) * 100))
      },
    })
  },

  preview(projectId: number) {
    return api.get<Blob>(`/api/projects/${projectId}/preview.pdf`, { responseType: 'blob' })
  },

  getPageInfo(projectId: number) {
    return api.get<{ page_count: number }>(`/api/projects/${projectId}/pages`)
  },

  getSlideTitles(projectId: number) {
    return api.get<{ page_count: number; slides: { index: number; title: string }[] }>(
      `/api/projects/${projectId}/slide-titles`,
    )
  },

  getPermissions(projectId: number) {
    return api.get<{
      owner_id: number
      is_owner: boolean
      permissions: { key: string; label: string; enabled: boolean }[]
    }>(`/api/projects/${projectId}/permissions`)
  },

  updatePermissions(projectId: number, permissions: string[]) {
    return api.put<{ message: string }>(`/api/projects/${projectId}/permissions`, permissions)
  },
}
