import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Bot, Loader2, MessageSquare, Send } from 'lucide-react';
import { PageHeader, TrustNote } from '../../components/common/UI';
import { apiRequest } from '../../services/api';
import { useUIStore } from '../../stores/uiStore';
import type { Equipment } from '../../types';

const QUICK_PROMPTS = [
  'Which equipment currently requires attention?',
  'Which sensors influenced the latest analysis (SHAP)?',
  'What evidence supports the leading fault hypothesis?',
  'Show unresolved open maintenance tasks and recommendations.',
  'What additional measurements would improve this investigation?',
];

export function AssistantPage() {
  const qc = useQueryClient();
  const pushToast = useUIStore((s) => s.pushToast);

  const [equipmentId, setEquipmentId] = useState('');
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [messages, setMessages] = useState<any[]>([]);

  const { data: status } = useQuery({ queryKey: ['assistant-status'], queryFn: () => apiRequest<any>('/assistant/status') });
  const { data: assetsData } = useQuery({ queryKey: ['assets-compact'], queryFn: () => apiRequest<{ items: Equipment[] }>('/assets?page_size=100') });
  const { data: convsData } = useQuery({ queryKey: ['assistant-convs'], queryFn: () => apiRequest<{ items: any[] }>('/assistant/conversations') });

  const sendMessage = async (text: string) => {
    if (!text.trim() || sending) return;
    const userMsg = { id: `u-${Date.now()}`, role: 'user', content: text.trim() };
    setMessages((m) => [...m, userMsg]);
    setInput('');
    setSending(true);
    try {
      const res = await apiRequest<any>('/assistant/chat', {
        method: 'POST',
        body: JSON.stringify({
          message: text.trim(),
          equipment_id: equipmentId || undefined,
          conversation_id: conversationId || undefined,
        }),
      });
      setConversationId(res.conversation_id);
      setMessages((m) => [...m, res.message]);
      qc.invalidateQueries({ queryKey: ['assistant-convs'] });
    } catch (e: any) {
      pushToast({ type: 'error', title: 'Assistant error', message: e.message });
    } finally {
      setSending(false);
    }
  };

  const loadConversation = async (id: string) => {
    const conv = await apiRequest<any>(`/assistant/conversations/${id}`);
    setConversationId(conv.id);
    setEquipmentId(conv.equipment_id || '');
    setMessages(conv.messages || []);
  };

  return (
    <div className="animate-fade-in">
      <PageHeader
        title="AI Maintenance Assistant"
        subtitle="Evidence-grounded natural-language guidance over your authorized equipment, analysis runs, and maintenance records."
        breadcrumbs={[{ label: 'Command Center', to: '/app' }, { label: 'AI Assistant' }]}
        badge={
          <span className="rounded-full border border-[#00D5FF]/35 bg-[#00D5FF]/10 px-2.5 py-0.5 font-mono text-[10px] text-[#00D5FF]">
            Provider: {status?.active_provider || 'deterministic'}{status?.model ? ` (${status.model})` : ''}
          </span>
        }
      />

      <div className="grid gap-5 lg:grid-cols-12">
        {/* Sidebar: History + Context */}
        <div className="space-y-4 lg:col-span-3">
          <div className="pq-card p-4">
            <label className="mb-1.5 block text-xs font-semibold text-white">Equipment Context</label>
            <select value={equipmentId} onChange={(e) => setEquipmentId(e.target.value)} className="pq-input text-xs">
              <option value="">All Authorized Equipment</option>
              {(assetsData?.items || []).map((a) => (
                <option key={a.id} value={a.id}>{a.asset_code} — {a.name}</option>
              ))}
            </select>
            <button onClick={() => { setConversationId(null); setMessages([]); }} className="pq-btn-secondary mt-3 w-full py-1.5 text-xs">
              + New Investigation Session
            </button>
          </div>

          <div className="pq-card p-4">
            <div className="mb-2 text-xs font-semibold text-white flex items-center gap-1.5"><MessageSquare className="h-3.5 w-3.5 text-[#00D5FF]" /> Recent Sessions</div>
            <div className="space-y-1.5 max-h-[280px] overflow-y-auto">
              {(convsData?.items || []).map((c) => (
                <button
                  key={c.id}
                  onClick={() => loadConversation(c.id)}
                  className={`w-full rounded-lg border px-2.5 py-2 text-left text-[11px] truncate transition ${conversationId === c.id ? 'border-[#00D5FF] bg-[#00D5FF]/10 text-white' : 'border-transparent hover:bg-[#1B2940] text-[#9AAAC0]'}`}
                >
                  {c.title}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Chat Area */}
        <div className="pq-card flex min-h-[540px] flex-col lg:col-span-9">
          <div className="flex-1 space-y-4 overflow-y-auto p-5">
            {messages.length === 0 ? (
              <div className="py-10 text-center">
                <Bot className="mx-auto mb-3 h-10 w-10 text-[#00D5FF]" />
                <h3 className="text-base font-semibold text-white">Ask about your equipment, evidence, or open work orders</h3>
                <p className="mt-1 text-xs text-[#9AAAC0]">Every response cites stored records and flags demo data or uncertainty. No fabricated readings.</p>
                <div className="mx-auto mt-5 flex max-w-2xl flex-wrap justify-center gap-2">
                  {QUICK_PROMPTS.map((q) => (
                    <button key={q} onClick={() => sendMessage(q)} className="rounded-lg border border-[#27354A] bg-[#0F1826] px-3 py-1.5 text-xs text-[#C7D3E3] hover:border-[#00D5FF]/50 hover:text-white transition">
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((m) => (
                <div key={m.id} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                  <div className={`max-w-[85%] rounded-xl px-4 py-3 text-xs leading-relaxed whitespace-pre-wrap ${m.role === 'user' ? 'bg-gradient-to-r from-[#00D5FF]/20 to-[#00E0B8]/15 border border-[#00D5FF]/35 text-white' : 'bg-[#0F1826] border border-[#27354A] text-[#E5EDF7]'}`}>
                    {m.content}
                    {m.evidence_refs && m.evidence_refs.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1.5 border-t border-[#27354A] pt-2 text-[10px] font-mono text-[#00E0B8]">
                        {m.evidence_refs.map((r: any, i: number) => <span key={i} className="rounded bg-[#00E0B8]/10 px-1.5 py-0.5">ref: {r.label}</span>)}
                      </div>
                    )}
                    {m.uncertainty_note && (
                      <div className="mt-1.5 text-[10px] text-[#9AAAC0] italic">{m.uncertainty_note}</div>
                    )}
                  </div>
                </div>
              ))
            )}
            {sending && (
              <div className="flex items-center gap-2 text-xs text-[#00D5FF]"><Loader2 className="h-4 w-4 animate-spin" /> Querying authorized records...</div>
            )}
          </div>

          <div className="border-t border-[#27354A] p-4 space-y-2.5">
            <form onSubmit={(e) => { e.preventDefault(); sendMessage(input); }} className="flex gap-2">
              <input value={input} onChange={(e) => setInput(e.target.value)} placeholder="Ask about SHAP evidence, open tasks, or suspected faults..." className="pq-input text-xs" />
              <button type="submit" disabled={sending || !input.trim()} className="pq-btn-primary px-4 text-xs">
                <Send className="h-3.5 w-3.5" /> Send
              </button>
            </form>
            <TrustNote text="Optional Gemini / Groq keys run exclusively on the backend. Without API keys, the deterministic SQL-grounded responder remains active." />
          </div>
        </div>
      </div>
    </div>
  );
}
