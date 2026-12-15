// API client — proxied through Vite dev server to FastAPI on :8000

// export interface ChatMessage {
//   role: "user" | "assistant";
//   content: string;
// }

// export interface ChatMessage {
//   id: string;                    // ← add this
//   role: 'user' | 'assistant' | 'system';
//   content: string;
//   timestamp: Date;               // ← add this if missing
//   sources?: any[];               // ← add this if you use sources
// }

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  timestamp: Date;
  sources?: any[];          // optional, only if you use it
}

export interface ApiSource {
  title?: string;
  url?: string;
  description?: string;
  text?: string;
  score?: number;
  type?: string;
  metadata?: Record<string, unknown>;
}

export interface ApiResponse {
  answer: string;
  sources: ApiSource[];
  timestamp: string;
}

export async function generateResponse(
  message: string,
  history: ChatMessage[],
  webSearchEnabled: boolean = false
): Promise<ApiResponse> {
  const res = await fetch("/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      message,
      conversation_history: history.map((m) => ({
        role: m.role,
        content: m.content,
      })),
      web_search_enabled: webSearchEnabled,
    }),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail ?? "Chat request failed");
  }

  return res.json();
}

const ACTION_PROMPTS: Record<'feasibility' | 'case_study' | 'executive_report', string> = {
  feasibility:
    'Provide a structured feasibility analysis (technical, operational, financial, legal/regulatory, and risks) based on our discussion and the following topic:',
  case_study:
    'Provide a structured governance case study (background, implementation approach, outcomes, lessons learned, and recommendations) based on our discussion and the following topic:',
  executive_report:
    'Provide a concise executive report (executive summary, key findings, strategic options, and actionable recommendations) based on our discussion and the following topic:',
};

export async function generateActionResponse(
  action: 'feasibility' | 'case_study' | 'executive_report',
  originalMessage: string,
  history: ChatMessage[]
): Promise<ApiResponse> {
  const prompt = `${ACTION_PROMPTS[action]}\n\n${originalMessage}`;
  return generateResponse(prompt, history, false);
}
