const BASE_URL = "http://localhost:8000/api";

export interface Source {
  title: string;
  source_type: string;
  url?: string;
}

export interface Message {
  id: number;
  session_id: string;
  role: "user" | "assistant";
  content: string;
  sources?: Source[];
}

export interface Artifact {
  id: string;
  session_id: string;
  title: string;
  artifact_type: "markdown" | "html";
  content: string;
}

export async function createSession(): Promise<{ id: string }> {
  const res = await fetch(`${BASE_URL}/sessions`, { method: "POST" });
  if (!res.ok) throw new Error("Failed to create session");
  return res.json();
}

export async function sendMessage(sessionId: string, content: string): Promise<Message> {
  const res = await fetch(`${BASE_URL}/sessions/${sessionId}/messages`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ content }),
  });
  if (!res.ok) {
    throw new Error("Failed to send message");
  }
  return res.json();
}

export async function getArtifact(sessionId: string, artifactId: string): Promise<Artifact> {
  const res = await fetch(`${BASE_URL}/sessions/${sessionId}/artifacts/${artifactId}`);
  if (!res.ok) throw new Error("Failed to fetch artifact");
  return res.json();
}
