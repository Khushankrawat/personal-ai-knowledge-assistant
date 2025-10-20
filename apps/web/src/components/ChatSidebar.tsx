"use client"

import { useEffect, useState } from "react"
import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Input } from "@/components/ui/input"
import { Plus, MessageSquare, Pencil, Trash2, Check, X, EllipsisVertical } from "lucide-react"

interface ChatSummary {
  id: string
  title: string
  created_at?: string
  updated_at?: string
}

export default function ChatSidebar({
  selectedChatId,
  onSelect,
}: {
  selectedChatId?: string | null
  onSelect: (chatId: string) => void
}) {
  const [chats, setChats] = useState<ChatSummary[]>([])
  const [isCreating, setIsCreating] = useState(false)
  const [editingId, setEditingId] = useState<string | null>(null)
  const [editTitle, setEditTitle] = useState("")
  const [openMenuId, setOpenMenuId] = useState<string | null>(null)

  const loadChats = async () => {
    const res = await fetch("/api/v1/chats")
    if (res.ok) {
      const data = await res.json()
      setChats(data)
    }
  }

  useEffect(() => {
    loadChats()
  }, [])

  const createChat = async () => {
    const res = await fetch("/api/v1/chats", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({}), // backend will auto-title
    })
    if (res.ok) {
      const data = await res.json()
      setIsCreating(false)
      await loadChats()
      onSelect(data.id)
    }
  }

  const startEdit = (chat: ChatSummary) => {
    setEditingId(chat.id)
    setEditTitle(chat.title || "")
  }

  const cancelEdit = () => {
    setEditingId(null)
    setEditTitle("")
  }

  const saveTitle = async (chatId: string) => {
    const res = await fetch(`/api/v1/chats/${chatId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: editTitle })
    })
    if (res.ok) {
      await loadChats()
      setEditingId(null)
      setEditTitle("")
    }
  }

  const deleteChat = async (chatId: string) => {
    const confirmed = confirm("Delete this chat? This cannot be undone.")
    if (!confirmed) return
    const res = await fetch(`/api/v1/chats/${chatId}`, { method: "DELETE" })
    if (res.ok) {
      await loadChats()
      if (selectedChatId === chatId) onSelect("")
    }
  }

  return (
    <div className="w-72 border-r bg-white/60 dark:bg-slate-900/40 backdrop-blur-sm flex flex-col">
      <div className="p-3 border-b">
        <div className="flex items-center gap-2">
          <Button className="w-full" onClick={() => setIsCreating(true)}>
            <Plus className="h-4 w-4" /> New chat
          </Button>
        </div>
        {isCreating && (
          <div className="mt-3 flex gap-2">
            <Button className="w-full" variant="outline" onClick={createChat}>Create chat</Button>
          </div>
        )}
      </div>
      <ScrollArea className="flex-1">
        <div className="p-2 space-y-2">
          {chats.map((chat) => (
            <Card
              key={chat.id}
              className={`p-3 cursor-pointer transition-colors ${
                selectedChatId === chat.id
                  ? "border-blue-500 bg-blue-50/60 dark:bg-slate-800"
                  : "hover:bg-slate-50 dark:hover:bg-slate-800/50"
              }`}
              onClick={() => onSelect(chat.id)}
            >
              <div className="flex items-start gap-2">
                <div className="mt-0.5 rounded-md p-1 bg-slate-100 dark:bg-slate-800">
                  <MessageSquare className="h-4 w-4" />
                </div>
                <div className="min-w-0 flex-1">
                  {editingId === chat.id ? (
                    <div className="flex items-center gap-2">
                      <Input value={editTitle} onChange={(e) => setEditTitle(e.target.value)} />
                      <Button size="icon" variant="outline" onClick={(e) => { e.stopPropagation(); saveTitle(chat.id) }}>
                        <Check className="h-4 w-4" />
                      </Button>
                      <Button size="icon" variant="ghost" onClick={(e) => { e.stopPropagation(); cancelEdit() }}>
                        <X className="h-4 w-4" />
                      </Button>
                    </div>
                  ) : (
                    <>
                      <div className="font-medium truncate">{chat.title || "New chat"}</div>
                      <div className="text-xs text-slate-600 dark:text-slate-400 truncate">
                        {chat.updated_at ? new Date(chat.updated_at).toLocaleString() : ""}
                      </div>
                    </>
                  )}
                </div>
                {editingId !== chat.id && (
                  <div className="relative">
                    <Button
                      size="icon"
                      variant="ghost"
                      onClick={(e) => { e.stopPropagation(); setOpenMenuId(openMenuId === chat.id ? null : chat.id) }}
                    >
                      <EllipsisVertical className="h-4 w-4" />
                    </Button>
                    {openMenuId === chat.id && (
                      <div
                        className="absolute right-0 mt-2 w-40 rounded-md border bg-white shadow-md dark:bg-slate-800 z-10"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <button
                          className="w-full text-left px-3 py-2 text-sm hover:bg-slate-50 dark:hover:bg-slate-700 flex items-center gap-2"
                          onClick={() => { setOpenMenuId(null); startEdit(chat) }}
                        >
                          <Pencil className="h-4 w-4" /> Edit title
                        </button>
                        <button
                          className="w-full text-left px-3 py-2 text-sm hover:bg-slate-50 dark:hover:bg-slate-700 text-red-600 flex items-center gap-2"
                          onClick={() => { setOpenMenuId(null); deleteChat(chat.id) }}
                        >
                          <Trash2 className="h-4 w-4" /> Delete chat
                        </button>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </Card>
          ))}
          {chats.length === 0 && (
            <div className="text-sm text-slate-600 dark:text-slate-400 px-2 py-4">
              No chats yet. Create a new one to get started.
            </div>
          )}
        </div>
      </ScrollArea>
    </div>
  )
}


