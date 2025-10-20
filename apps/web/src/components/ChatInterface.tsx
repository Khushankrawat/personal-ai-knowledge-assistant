"use client"

import { useState, useRef, useEffect } from "react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Card } from "@/components/ui/card"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Send, FileText, Loader2, Bot, User, Sparkles, Copy, Check } from "lucide-react"

interface Message {
  id: string
  content: string
  role: "user" | "assistant"
  citations?: Citation[]
  timestamp: Date
}

interface Citation {
  chunk_id: string
  document_id: string
  confidence: number
  text: string
  spans: any
}

export default function ChatInterface({ chatId, onRequireNewChat }: { chatId: string | null, onRequireNewChat: () => void }) {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState("")
  const [isLoading, setIsLoading] = useState(false)
  const [copiedMessageId, setCopiedMessageId] = useState<string | null>(null)
  const scrollAreaRef = useRef<HTMLDivElement>(null)

  const scrollToBottom = () => {
    if (scrollAreaRef.current) {
      scrollAreaRef.current.scrollTop = scrollAreaRef.current.scrollHeight
    }
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages])

  const copyToClipboard = async (text: string, messageId: string) => {
    try {
      await navigator.clipboard.writeText(text)
      setCopiedMessageId(messageId)
      setTimeout(() => setCopiedMessageId(null), 2000)
    } catch (err) {
      console.error('Failed to copy text: ', err)
    }
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!input.trim() || isLoading) return

    const userMessage: Message = {
      id: Date.now().toString(),
      content: input,
      role: "user",
      timestamp: new Date()
    }

    setMessages(prev => [...prev, userMessage])
    setInput("")
    setIsLoading(true)

    try {
      const response = await fetch("/api/v1/chat/query", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ query: input, chat_id: chatId }),
      })

      if (!response.ok) {
        throw new Error("Failed to get response")
      }

      const reader = response.body?.getReader()
      if (!reader) {
        throw new Error("No response body")
      }

      let assistantMessage: Message = {
        id: (Date.now() + 1).toString(),
        content: "",
        role: "assistant",
        citations: [],
        timestamp: new Date()
      }

      setMessages(prev => [...prev, assistantMessage])

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        const chunk = new TextDecoder().decode(value)
        const lines = chunk.split('\n').filter(line => line.trim())

        for (const line of lines) {
          try {
            const data = JSON.parse(line)
            
            if (data.token) {
              setMessages(prev => 
                prev.map(msg => 
                  msg.id === assistantMessage.id 
                    ? { ...msg, content: msg.content + data.token }
                    : msg
                )
              )
            }

            if (data.citations) {
              setMessages(prev => 
                prev.map(msg => 
                  msg.id === assistantMessage.id 
                    ? { ...msg, citations: data.citations }
                    : msg
                )
              )
            }

            if (data.done) {
              setIsLoading(false)
            }
          } catch (e) {
            console.error("Error parsing chunk:", e)
          }
        }
      }
    } catch (error) {
      console.error("Error:", error)
      setMessages(prev => [...prev, {
        id: (Date.now() + 1).toString(),
        content: "Sorry, I encountered an error. Please try again.",
        role: "assistant",
        timestamp: new Date()
      }])
      setIsLoading(false)
    }
  }

  // Load existing messages if a chatId is selected
  useEffect(() => {
    const load = async () => {
      if (!chatId) {
        setMessages([])
        return
      }
      try {
        const res = await fetch(`/api/v1/chats/${chatId}`)
        if (res.ok) {
          const data = await res.json()
          const msgs = (data.messages || []).map((m: any) => ({
            id: m.id,
            content: m.content,
            role: m.role,
            timestamp: new Date(m.timestamp || Date.now()),
          }))
          setMessages(msgs)
        }
      } catch (e) {
        console.error(e)
      }
    }
    load()
  }, [chatId])

  return (
    <div className="flex flex-col h-[600px]">
      {/* Messages */}
      <ScrollArea className="flex-1 p-6" ref={scrollAreaRef}>
        <div className="space-y-6 max-w-4xl mx-auto">
          {messages.length === 0 && (
            <div className="text-center text-slate-700 dark:text-slate-300 mt-12">
              <div className="flex justify-center mb-6">
                <div className="flex h-16 w-16 items-center justify-center rounded-full bg-gradient-to-r from-blue-500 to-purple-600">
                  <Sparkles className="h-8 w-8 text-white" />
                </div>
              </div>
              <h3 className="text-xl font-semibold mb-2 text-slate-900 dark:text-white">Welcome to your AI Knowledge Assistant!</h3>
              <p className="text-sm mb-4 text-slate-700 dark:text-slate-300">Ask me anything about your knowledge base.</p>
              <div className="flex flex-wrap justify-center gap-2 text-xs">
                <span className="px-3 py-1 bg-blue-100 text-blue-700 rounded-full">RAG-powered</span>
                <span className="px-3 py-1 bg-green-100 text-green-700 rounded-full">Local-only</span>
                <span className="px-3 py-1 bg-purple-100 text-purple-700 rounded-full">Privacy-first</span>
              </div>
            </div>
          )}
          
          {messages.map((message, index) => (
            <div
              key={message.id}
              className={`flex gap-3 ${message.role === "user" ? "justify-end" : "justify-start"} animate-in slide-in-from-bottom-4 duration-300`}
              style={{ animationDelay: `${index * 100}ms` }}
            >
              {message.role === "assistant" && (
                <div className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-r from-blue-500 to-purple-600 flex-shrink-0 mt-1">
                  <Bot className="h-4 w-4 text-white" />
                </div>
              )}
              
              <div className={`max-w-[80%] ${message.role === "user" ? "order-first" : ""}`}>
                <Card className={`p-4 ${
                  message.role === "user" 
                    ? "bg-gradient-to-r from-blue-600 to-blue-700 text-white border-blue-600" 
                    : "bg-white dark:bg-slate-800 border-slate-200 dark:border-slate-700"
                }`}>
                  <div className="whitespace-pre-wrap leading-relaxed">{message.content}</div>
                  
                  {message.citations && message.citations.length > 0 && (
                    <div className="mt-4 pt-4 border-t border-slate-200 dark:border-slate-600">
                      <div className="flex items-center justify-between mb-3">
                        <p className="text-sm font-medium text-slate-700 dark:text-slate-300">Sources</p>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => copyToClipboard(message.content, message.id)}
                          className="h-6 w-6 p-0"
                        >
                          {copiedMessageId === message.id ? (
                            <Check className="h-3 w-3 text-green-600" />
                          ) : (
                            <Copy className="h-3 w-3" />
                          )}
                        </Button>
                      </div>
                      <div className="space-y-2">
                        {message.citations.map((citation, index) => (
                          <div key={index} className="text-xs bg-slate-50 dark:bg-slate-700 p-3 rounded-lg border border-slate-200 dark:border-slate-600">
                            <div className="flex items-center justify-between mb-1">
                              <span className="font-medium text-slate-700 dark:text-slate-300">Source {index + 1}</span>
                              <span className="text-slate-500 dark:text-slate-400">
                                {(citation.confidence * 100).toFixed(1)}% confidence
                              </span>
                            </div>
                            <div className="text-slate-700 dark:text-slate-300 line-clamp-2">
                              {citation.text}
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </Card>
                <div className="text-xs text-slate-600 dark:text-slate-400 mt-1 px-2">
                  {message.timestamp.toLocaleTimeString()}
                </div>
              </div>
              
              {message.role === "user" && (
                <div className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-r from-slate-500 to-slate-600 flex-shrink-0 mt-1">
                  <User className="h-4 w-4 text-white" />
                </div>
              )}
            </div>
          ))}
          
          {isLoading && (
            <div className="flex justify-start gap-3 animate-in slide-in-from-bottom-4 duration-300">
              <div className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-r from-blue-500 to-purple-600 flex-shrink-0 mt-1">
                <Bot className="h-4 w-4 text-white" />
              </div>
              <Card className="bg-white dark:bg-slate-800 border-slate-200 dark:border-slate-700 p-4">
                <div className="flex items-center gap-3">
                  <Loader2 className="h-4 w-4 animate-spin text-blue-600" />
                  <span className="text-slate-700 dark:text-slate-300">AI is thinking...</span>
                </div>
              </Card>
            </div>
          )}
        </div>
      </ScrollArea>

      {/* Input */}
      <div className="border-t bg-white/50 dark:bg-slate-800/50 backdrop-blur-sm p-6">
        <form onSubmit={handleSubmit} className="max-w-4xl mx-auto">
          <div className="flex gap-3">
            <Input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask me anything about your knowledge base..."
              disabled={isLoading}
              className="flex-1 h-12 text-base border-slate-300 dark:border-slate-600 focus:border-blue-500 focus:ring-blue-500"
            />
            <Button 
              type="submit" 
              disabled={isLoading || !input.trim()}
              className="h-12 px-6 bg-gradient-to-r from-blue-600 to-purple-600 hover:from-blue-700 hover:to-purple-700 disabled:opacity-50"
            >
              <Send className="h-4 w-4" />
            </Button>
          </div>
        </form>
      </div>
    </div>
  )
}
