import api from './client'

export interface Version {
  id: number
  project_id: number
  version_number: number
  description: string
  merged_by: number | null
  merger_name: string | null
  is_current: boolean
  created_at: string
}

export const versionApi = {
  list(projectId: number) {
    return api.get<Version[]>(`/api/projects/${projectId}/versions`)
  },

  download(versionId: number, onProgress?: (percent: number) => void) {
    return api.get(`/api/versions/${versionId}/download`, {
      responseType: 'blob',
      onDownloadProgress: (e) => {
        if (e.total && onProgress) onProgress(Math.round((e.loaded / e.total) * 100))
      },
    })
  },

  rollback(projectId: number, versionId: number) {
    return api.post<Version>(`/api/projects/${projectId}/rollback`, { version_id: versionId })
  },
}

export const mergeApi = {
  merge(projectId: number, taskIds: number[], submissionIds: Record<number, number> = {}, description: string = '') {
    return api.post<Version>(`/api/projects/${projectId}/merge`, { task_ids: taskIds, submission_ids: submissionIds, description })
  },

  preview(projectId: number) {
    return api.get(`/api/projects/${projectId}/merge-preview`)
  },
}
