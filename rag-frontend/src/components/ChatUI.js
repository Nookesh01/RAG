import { useState, useRef, useEffect } from "react";
import axios from "axios";
import { BASE_URL } from "../config";

function ChatUI() {
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef(null);
  const inputRef = useRef(null);

  // Auto-scroll to latest message
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const askQuestion = async () => {
    const trimmed = question.trim();
    if (!trimmed || loading) return;

    const userMsg = { role: "user", text: trimmed, id: Date.now() };
    setMessages(prev => [...prev, userMsg]);
    setQuestion("");
    setLoading(true);

    try {
      const res = await axios.post(`${BASE_URL}/ask`, { question: trimmed }, { timeout: 60000 });
      const botMsg = {
        role: "bot",
        text: res.data.answer,
        id: Date.now() + 1,
        sources: res.data.sources || []
      };
      setMessages(prev => [...prev, botMsg]);
    } catch (error) {
      const errorMsg = {
        role: "bot",
        text: "⚠️ Could not connect to backend. Make sure the server is running on port 8000.",
        id: Date.now() + 1,
        isError: true
      };
      setMessages(prev => [...prev, errorMsg]);
    }

    setLoading(false);
    inputRef.current?.focus();
  };

  const clearChat = () => setMessages([]);

  return (
    <div className="chat-container">
      <div className="chat-header">
        <div className="chat-header-left">
          <div className="header-icon">🤖</div>
          <div>
            <div className="header-title">AI Knowledge Assistant</div>
            <div className="header-subtitle">Ask anything from your documents & websites</div>
          </div>
        </div>
        {messages.length > 0 && (
          <button className="clear-btn" onClick={clearChat}>
            Clear Chat
          </button>
        )}
      </div>

      <div className="chat-messages">
        {messages.length === 0 && (
          <div className="empty-state">
            <div className="empty-icon">💬</div>
            <div className="empty-title">No messages yet</div>
            <div className="empty-desc">Upload documents or add websites, then ask a question!</div>
            <div className="suggestion-chips">
              {["Summarize the document", "What are the key points?", "Explain in simple terms"].map((s, i) => (
                <button key={i} className="chip" onClick={() => setQuestion(s)}>
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg) => (
          <div key={msg.id} className={`msg-wrapper ${msg.role}`}>
            {msg.role === "bot" && <div className="avatar bot-avatar">🤖</div>}
            <div className={`message ${msg.role === "user" ? "user-msg" : "bot-msg"} ${msg.isError ? "error-msg" : ""}`}>
              <div className="msg-text">{msg.text}</div>
              {msg.sources && msg.sources.length > 0 && (
                <div className="sources">
                  <span className="sources-label">Sources:</span>
                  {msg.sources.map((s, i) => (
                    <span key={i} className="source-tag">{s}</span>
                  ))}
                </div>
              )}
            </div>
            {msg.role === "user" && <div className="avatar user-avatar">👤</div>}
          </div>
        ))}

        {loading && (
          <div className="msg-wrapper bot">
            <div className="avatar bot-avatar">🤖</div>
            <div className="bot-msg thinking">
              <span className="dot" /><span className="dot" /><span className="dot" />
            </div>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      <div className="chat-input">
        <div className={`input-box ${loading ? "disabled" : ""}`}>
          <input
            ref={inputRef}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask a question about your knowledge sources..."
            onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) askQuestion(); }}
            disabled={loading}
          />
          <button onClick={askQuestion} disabled={loading || !question.trim()} className="send-btn">
            {loading ? (
              <span className="spinner" />
            ) : (
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <line x1="22" y1="2" x2="11" y2="13" />
                <polygon points="22 2 15 22 11 13 2 9 22 2" />
              </svg>
            )}
          </button>
        </div>
        <div className="input-hint">Press Enter to send · Shift+Enter for new line</div>
      </div>
    </div>
  );
}

export default ChatUI;