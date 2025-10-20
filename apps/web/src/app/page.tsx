"use client"

import { useState } from "react"
import ChatInterface from "@/components/ChatInterface"
import ChatSidebar from "@/components/ChatSidebar"
import SourceManagement from "@/components/SourceManagement"
import { MessageSquare, FolderPlus, Sparkles } from "lucide-react"

export default function Home() {
  const [activeTab, setActiveTab] = useState<"chat" | "sources">("chat")
  const [chatId, setChatId] = useState<string | null>(null)

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-blue-50 to-indigo-100 dark:from-slate-900 dark:via-slate-800 dark:to-slate-900">
      {/* Header */}
      <header className="border-b bg-white/80 backdrop-blur-sm dark:bg-slate-900/80">
        <div className="container mx-auto px-4 py-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-gradient-to-r from-blue-600 to-purple-600">
                <Sparkles className="h-6 w-6 text-white" />
              </div>
              <div>
                <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
                  AI Knowledge Assistant
                </h1>
                <p className="text-sm text-slate-700 dark:text-slate-300">
                  Your personal RAG-powered knowledge companion
                </p>
              </div>
            </div>
            <div className="hidden md:flex items-center space-x-2 text-sm text-slate-700 dark:text-slate-300">
              <div className="h-2 w-2 rounded-full bg-green-500"></div>
              <span>System Online</span>
            </div>
          </div>
        </div>
      </header>

      {/* Tab Navigation */}
      <div className="bg-white/50 backdrop-blur-sm border-b dark:bg-slate-800/50">
        <div className="container mx-auto px-4">
          <div className="flex space-x-8">
            <button
              onClick={() => setActiveTab("chat")}
              className={`flex items-center gap-2 py-4 px-1 border-b-2 font-medium text-sm transition-colors ${
                activeTab === "chat"
                  ? "border-blue-500 text-blue-600"
                  : "border-transparent text-slate-600 dark:text-slate-400 hover:text-slate-800 dark:hover:text-slate-200"
              }`}
            >
              <MessageSquare className="h-4 w-4" />
              Chat
            </button>
            <button
              onClick={() => setActiveTab("sources")}
              className={`flex items-center gap-2 py-4 px-1 border-b-2 font-medium text-sm transition-colors ${
                activeTab === "sources"
                  ? "border-blue-500 text-blue-600"
                  : "border-transparent text-slate-600 dark:text-slate-400 hover:text-slate-800 dark:hover:text-slate-200"
              }`}
            >
              <FolderPlus className="h-4 w-4" />
              Sources
            </button>
          </div>
        </div>
      </div>

      {/* Main Content */}
      <main className="container mx-auto px-4 py-8">
            <div className="mx-auto max-w-6xl">
              <div className="bg-white/70 backdrop-blur-sm rounded-2xl shadow-xl border border-white/20 dark:bg-slate-800/70 dark:border-slate-700/50 overflow-hidden">
                {activeTab === "chat" && (
                  <div className="flex h-[650px]">
                    <ChatSidebar selectedChatId={chatId} onSelect={setChatId} />
                    <div className="flex-1">
                      <ChatInterface key={chatId || "new"} chatId={chatId} onRequireNewChat={() => setChatId(null)} />
                    </div>
                  </div>
                )}
                {activeTab === "sources" && <SourceManagement />}
              </div>
            </div>
      </main>

      {/* Footer */}
      <footer className="border-t bg-white/50 backdrop-blur-sm dark:bg-slate-900/50 mt-16">
        <div className="container mx-auto px-4 py-6">
          <div className="flex flex-col md:flex-row items-center justify-between text-sm">
            <div className="flex items-center space-x-4">
              <span className="text-slate-700 dark:text-slate-300">Built with Next.js, FastAPI, and Tailwind CSS</span>
            </div>
            <div className="flex items-center space-x-4 mt-4 md:mt-0">
              <span className="text-slate-700 dark:text-slate-300">Privacy-first • Local-only • Open source</span>
            </div>
          </div>
        </div>
      </footer>
    </div>
  )
}