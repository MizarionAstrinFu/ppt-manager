import api from './client'

export interface Task {
  id: number
  project_id: number
  assigned_to: number | null
  is_public: boolean
  assignee_name: string | null
  title: string
  page_numbers: string
  edit_type: string
  insert_position: number | null
  instructions: string
  status: string
  created_by: number
  created_at: string
  updated_at: string
}

export const taskApi = {
  listByProject(projectId: number) {
    return api.get<Task[]>(`/api/projects/${projectId}/tasks`)
  },

  myTasks() {
    return api.get<Task[]>('/api/tasks/my')
  },

  create(projectId: number, data: {
    assigned_to: number | null
    is_public?: boolean
    title: string
    page_numbers: string
    edit_type: string
    insert_position?: number | null
    instructions?: string
  }) {
    return api.post<Task>(`/api/projects/${projectId}/tasks`, data)
  },

  submit(taskId: number, file: File, onProgress?: (percent: number) => void) {
    const formData = new FormData()
    formData.append('file', file)
    return api.put<Task>(`/api/tasks/${taskId}/submit`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: (e) => {
        if (e.total && onProgress) onProgress(Math.round((e.loaded / e.total) * 100))
      },
    })
  },

  downloadAssignedPage(taskId: number, onProgress?: (percent: number) => void) {
    return api.get(`/api/tasks/${taskId}/download-page`, {
      responseType: 'blob',
      onDownloadProgress: (e) => {
        if (e.total && onProgress) onProgress(Math.round((e.loaded / e.total) * 100))
      },
    })
  },

  downloadContext(taskId: number, onProgress?: (percent: number) => void) {
    return api.get(`/api/tasks/${taskId}/download-context`, {
      responseType: 'blob',
      onDownloadProgress: (e) => {
        if (e.total && onProgress) onProgress(Math.round((e.loaded / e.total) * 100))
      },
    })
  },

  listSubmissions(taskId: number) {
    return api.get<{
      id: number
      task_id: number
      uploaded_by: number
      uploader_name: string | null
      created_at: string
    }[]>(`/api/tasks/${taskId}/submissions`)
  },

  downloadSubmission(taskId: number, submissionId: number = 0, onProgress?: (percent: number) => void) {
    return api.get(`/api/tasks/${taskId}/download-submission`, {
      params: { submission_id: submissionId },
      responseType: 'blob',
      onDownloadProgress: (e) => {
        if (e.total && onProgress) onProgress(Math.round((e.loaded / e.total) * 100))
      },
    })
  },

  downloaders(taskId: number) {
    return api.get<{
      user_id: number
      username: string | null
      downloaded_at: string
    }[]>(`/api/tasks/${taskId}/downloaders`)
  },

  remove(taskId: number) {
    return api.delete(`/api/tasks/${taskId}`)
  },
}
