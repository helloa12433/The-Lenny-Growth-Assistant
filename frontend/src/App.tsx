import { useState, useEffect, useRef } from 'react';
import ReactMarkdown from 'react-markdown';
import { createSession, sendMessage, getArtifact } from './api';
import type { Message, Artifact } from './api';
import './index.css';

function App() {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeArtifact, setActiveArtifact] = useState<Artifact | null>(null);
  
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    initSession();
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const initSession = async () => {
    try {
      const session = await createSession();
      setSessionId(session.id);
      setMessages([{
        id: Date.now(),
        session_id: session.id,
        role: 'assistant',
        content: 'Hello! I am the Lenny Growth Assistant. Ask me a product or growth question, or ask me to write a Ship 30 essay based on Lenny\'s insights.'
      }]);
      setActiveArtifact(null);
    } catch (err) {
      setError('Failed to connect to backend.');
    }
  };

  const handleSend = async () => {
    if (!input.trim() || !sessionId || isLoading) return;
    
    const userMsg = input.trim();
    setInput('');
    setError(null);
    setIsLoading(true);
    
    setMessages(prev => [...prev, {
      id: Date.now(),
      session_id: sessionId,
      role: 'user',
      content: userMsg
    }]);

    try {
      const responseMsg = await sendMessage(sessionId, userMsg);
      setMessages(prev => [...prev, responseMsg]);
      
      try {
        const parsed = JSON.parse(responseMsg.content);
        if (parsed.artifact_id) {
          const artifact = await getArtifact(sessionId, parsed.artifact_id);
          setActiveArtifact(artifact);
        }
      } catch (e) {
        // Normal text response, ignore
      }
      
    } catch (err: any) {
      setError(err.message || 'Failed to send message.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="layout">
      <main className="chat-container">
        <header className="chat-header">
          <h2>The Lenny Growth Assistant</h2>
          <button onClick={initSession}>New Chat</button>
        </header>

        <div className="messages">
          {messages.map((msg, i) => {
            let displayContent = msg.content;
            let isArtifactLink = false;
            let parsedArtifactId = "";
            try {
               const parsed = JSON.parse(msg.content);
               if (parsed.artifact_id) {
                 isArtifactLink = true;
                 parsedArtifactId = parsed.artifact_id;
                 displayContent = `Generated ${parsed.artifact_type} artifact: ${parsed.artifact_title}`;
               }
            } catch(e) {}

            return (
              <div key={i} className={`message ${msg.role}`}>
                <div className="message-content">
                  <ReactMarkdown>{displayContent}</ReactMarkdown>
                  
                  {isArtifactLink && (
                    <button 
                      className="artifact-btn"
                      onClick={async () => {
                        if(sessionId) {
                          const art = await getArtifact(sessionId, parsedArtifactId);
                          setActiveArtifact(art);
                        }
                      }}>
                      View Artifact
                    </button>
                  )}
                  
                  {msg.sources && msg.sources.length > 0 && (
                    <div className="sources">
                      <h4>Sources</h4>
                      <ul>
                        {msg.sources.map((src, idx) => (
                          <li key={idx}>
                            {src.title} <em>({src.source_type})</em>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
          {isLoading && <div className="message assistant"><div className="loading">Generating response...</div></div>}
          {error && <div className="error-banner">{error}</div>}
          <div ref={messagesEndRef} />
        </div>
        
        <div className="input-area">
          <textarea 
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask a question... (Shift+Enter for new line)"
            disabled={isLoading || !sessionId}
            rows={2}
          />
          <button onClick={handleSend} disabled={!input.trim() || isLoading || !sessionId}>
            Send
          </button>
        </div>
      </main>

      {activeArtifact && (
        <aside className="artifact-viewer">
          <header className="artifact-header">
            <h3>{activeArtifact.title}</h3>
            <button onClick={() => setActiveArtifact(null)}>Close</button>
          </header>
          <div className="artifact-content">
            {activeArtifact.artifact_type === 'markdown' ? (
              <div className="markdown-body">
                <ReactMarkdown>{activeArtifact.content}</ReactMarkdown>
              </div>
            ) : (
              <iframe 
                title="HTML Artifact Viewer"
                srcDoc={activeArtifact.content}
                sandbox=""
                className="html-sandbox"
              />
            )}
          </div>
        </aside>
      )}
    </div>
  );
}

export default App;
