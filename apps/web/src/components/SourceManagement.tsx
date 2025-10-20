"use client"

import { useState, useEffect } from "react"
import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { ScrollArea } from "@/components/ui/scroll-area"
import { FolderPlus, FileText, Trash2, Loader2, CheckCircle, XCircle, Upload, Database, Clock, AlertCircle } from "lucide-react"

interface Source {
  id: string
  type: string
  uri: string
  title: string
  tags: string[]
  created_at: string
  updated_at: string
}

interface IngestJob {
  id: string
  source_id: string
  status: "pending" | "running" | "completed" | "failed"
  started_at: string
  finished_at?: string
  stats?: any
  error_message?: string
}

export default function SourceManagement() {
  const [sources, setSources] = useState<Source[]>([])
  const [ingestPath, setIngestPath] = useState("")
  const [isLoading, setIsLoading] = useState(false)
  const [ingestJobs, setIngestJobs] = useState<IngestJob[]>([])

  useEffect(() => {
    fetchSources()
    fetchIngestJobs()
  }, [])

  const fetchSources = async () => {
    try {
      const response = await fetch("/api/v1/sources")
      const data = await response.json()
      setSources(data)
    } catch (error) {
      console.error("Error fetching sources:", error)
    }
  }

  const fetchIngestJobs = async () => {
    try {
      // This would need to be implemented in the API
      // For now, we'll simulate it
      setIngestJobs([])
    } catch (error) {
      console.error("Error fetching ingest jobs:", error)
    }
  }

  const handleIngest = async () => {
    if (!ingestPath.trim()) return

    setIsLoading(true)
    try {
      const response = await fetch("/api/v1/ingest/local", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          path: ingestPath,
          recursive: true,
          tags: []
        }),
      })

      if (response.ok) {
        const data = await response.json()
        setIngestPath("")
        fetchSources()
        fetchIngestJobs()
      } else {
        console.error("Failed to start ingestion")
      }
    } catch (error) {
      console.error("Error starting ingestion:", error)
    } finally {
      setIsLoading(false)
    }
  }

  const handleDeleteSource = async (sourceId: string) => {
    if (!confirm("Are you sure you want to delete this source?")) return

    try {
      const response = await fetch(`/api/v1/sources/${sourceId}`, {
        method: "DELETE",
      })

      if (response.ok) {
        fetchSources()
      } else {
        console.error("Failed to delete source")
      }
    } catch (error) {
      console.error("Error deleting source:", error)
    }
  }

  const getStatusIcon = (status: string) => {
    switch (status) {
      case "completed":
        return <CheckCircle className="h-4 w-4 text-green-500" />
      case "failed":
        return <XCircle className="h-4 w-4 text-red-500" />
      case "running":
        return <Loader2 className="h-4 w-4 text-blue-500 animate-spin" />
      default:
        return <Loader2 className="h-4 w-4 text-gray-500" />
    }
  }

  return (
    <div className="flex flex-col h-[600px]">
      <div className="flex-1 p-6">
        <div className="max-w-4xl mx-auto space-y-6">
          {/* Add Source */}
          <Card className="p-6 bg-gradient-to-r from-blue-50 to-purple-50 dark:from-blue-900/20 dark:to-purple-900/20 border-blue-200 dark:border-blue-800">
            <div className="flex items-center gap-3 mb-4">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-gradient-to-r from-blue-600 to-purple-600">
                <Upload className="h-5 w-5 text-white" />
              </div>
              <div>
                <h2 className="text-lg font-semibold text-slate-900 dark:text-white">Add New Source</h2>
                <p className="text-sm text-slate-700 dark:text-slate-300">Import documents from your local filesystem</p>
              </div>
            </div>
            <div className="flex gap-3">
              <Input
                value={ingestPath}
                onChange={(e) => setIngestPath(e.target.value)}
                placeholder="Enter path to folder or file..."
                disabled={isLoading}
                className="flex-1 h-12 text-base border-slate-300 dark:border-slate-600 focus:border-blue-500 focus:ring-blue-500"
              />
              <Button 
                onClick={handleIngest} 
                disabled={isLoading || !ingestPath.trim()}
                className="h-12 px-6 bg-gradient-to-r from-blue-600 to-purple-600 hover:from-blue-700 hover:to-purple-700 disabled:opacity-50"
              >
                {isLoading ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <FolderPlus className="h-4 w-4" />
                )}
                Ingest
              </Button>
            </div>
            <div className="mt-4 flex items-center gap-2 text-sm text-slate-700 dark:text-slate-300">
              <AlertCircle className="h-4 w-4" />
              <span>Supported formats: PDF, DOCX, TXT, MD, HTML</span>
            </div>
          </Card>

          {/* Sources List */}
          <Card className="p-6">
            <div className="flex items-center justify-between mb-6">
              <div className="flex items-center gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-gradient-to-r from-green-600 to-emerald-600">
                  <Database className="h-5 w-5 text-white" />
                </div>
                <div>
                  <h2 className="text-lg font-semibold text-slate-900 dark:text-white">Knowledge Sources</h2>
                  <p className="text-sm text-slate-700 dark:text-slate-300">{sources.length} sources configured</p>
                </div>
              </div>
              <div className="flex items-center gap-2 text-sm text-slate-600 dark:text-slate-400">
                <Clock className="h-4 w-4" />
                <span>Last updated: {new Date().toLocaleTimeString()}</span>
              </div>
            </div>
            
            <ScrollArea className="h-80">
              <div className="space-y-3">
                {sources.length === 0 ? (
                  <div className="text-center text-slate-700 dark:text-slate-300 py-12">
                    <div className="flex justify-center mb-4">
                      <div className="flex h-16 w-16 items-center justify-center rounded-full bg-slate-100 dark:bg-slate-800">
                        <FileText className="h-8 w-8 text-slate-400" />
                      </div>
                    </div>
                    <h3 className="text-lg font-medium mb-2">No sources yet</h3>
                    <p className="text-sm">Add a folder or file to start building your knowledge base!</p>
                  </div>
                ) : (
                  sources.map((source, index) => (
                    <div 
                      key={source.id} 
                      className="flex items-center justify-between p-4 border border-slate-200 dark:border-slate-700 rounded-lg hover:bg-slate-50 dark:hover:bg-slate-800/50 transition-colors animate-in slide-in-from-bottom-4 duration-300"
                      style={{ animationDelay: `${index * 100}ms` }}
                    >
                      <div className="flex items-center gap-4">
                        <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-gradient-to-r from-slate-500 to-slate-600">
                          <FileText className="h-5 w-5 text-white" />
                        </div>
                        <div>
                          <div className="font-medium text-slate-900 dark:text-white">{source.title}</div>
                          <div className="text-sm text-slate-700 dark:text-slate-300 font-mono">{source.uri}</div>
                          <div className="flex items-center gap-2 mt-1">
                            <span className="text-xs bg-blue-100 dark:bg-blue-900/30 text-blue-700 dark:text-blue-300 px-2 py-1 rounded-full">
                              {source.type}
                            </span>
                            <span className="text-xs text-slate-600 dark:text-slate-400">
                              Added {new Date(source.created_at).toLocaleDateString()}
                            </span>
                          </div>
                        </div>
                      </div>
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => handleDeleteSource(source.id)}
                        className="text-red-600 hover:text-red-700 hover:bg-red-50 dark:hover:bg-red-900/20"
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                  ))
                )}
              </div>
            </ScrollArea>
          </Card>

          {/* Ingest Jobs */}
          {ingestJobs.length > 0 && (
            <Card className="p-6">
              <div className="flex items-center gap-3 mb-4">
                <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-gradient-to-r from-orange-600 to-red-600">
                  <Clock className="h-5 w-5 text-white" />
                </div>
                <div>
                  <h2 className="text-lg font-semibold text-slate-900 dark:text-white">Recent Jobs</h2>
                  <p className="text-sm text-slate-700 dark:text-slate-300">Track your ingestion progress</p>
                </div>
              </div>
              <div className="space-y-3">
                {ingestJobs.map((job, index) => (
                  <div 
                    key={job.id} 
                    className="flex items-center justify-between p-4 border border-slate-200 dark:border-slate-700 rounded-lg animate-in slide-in-from-bottom-4 duration-300"
                    style={{ animationDelay: `${index * 100}ms` }}
                  >
                    <div className="flex items-center gap-4">
                      {getStatusIcon(job.status)}
                      <div>
                        <div className="font-medium capitalize text-slate-900 dark:text-white">{job.status}</div>
                        <div className="text-sm text-slate-700 dark:text-slate-300">
                          Started: {new Date(job.started_at).toLocaleString()}
                        </div>
                        {job.error_message && (
                          <div className="text-sm text-red-600 dark:text-red-400 mt-1">{job.error_message}</div>
                        )}
                      </div>
                    </div>
                    {job.stats && (
                      <div className="text-sm text-slate-600 dark:text-slate-400 text-right">
                        <div>{job.stats.total_documents} documents</div>
                        <div>{job.stats.total_chunks} chunks</div>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </Card>
          )}
        </div>
      </div>
    </div>
  )
}
