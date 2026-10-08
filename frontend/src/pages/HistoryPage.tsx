import { friendlyError } from '../services/friendlyError';
import { peekResponse } from '../services/offline';
import { pollWhileVisible } from '../services/polling';
import React, { useState, useEffect, useRef } from 'react';
import {
  Clock,
  Trash2,
  Search,
  MessageSquare,
  User,
  Users,
  Sparkles,
  Eye,
  FileText,
} from 'lucide-react';
import { api } from '../services/api';
import { Message } from '../types';
import { TableRowSkeleton } from '../components/Skeletons';
import { useToast } from '../hooks/useToast';
import { PageHeader } from '../components/PageHeader';
import { MessageDetailsModal } from '../components/MessageDetailsModal';
import { ChannelIcon, EmailIcon, WhatsAppIcon } from '../components/ChannelIcon';

export const HistoryPage: React.FC = () => {
  const [messages, setMessages] = useState<Message[]>(() => peekResponse<{messages: Message[]}>('/api/history/')?.messages || []);
  const [loading, setLoading] = useState(() => !peekResponse('/api/history/'));
  const [loadingMore, setLoadingMore] = useState(false);
  const [total, setTotal] = useState(() => peekResponse<{count:number}>('/api/history/')?.count || 0);
  const [reachedEnd, setReachedEnd] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fetchingRef = useRef(false);
  const [activeTab, setActiveTab] = useState('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedMessage, setSelectedMessage] = useState<Message | null>(null);
  const { showToast } = useToast();

  const fetchHistory = (isInitial = false) => {
    if (fetchingRef.current) return;
    fetchingRef.current = true;
    if (isInitial && !peekResponse('/api/history/')) setLoading(true);
    api
      .getHistory()
      .then((res) => {
        const incoming = res.messages || [];
        setMessages((current) => {
          if (!incoming.length) return res.count === 0 ? [] : current;
          const seen = new Set(incoming.map((message) => message.id));
          return [...incoming, ...current.filter((message) => !seen.has(message.id) && message.id < incoming[incoming.length - 1].id)];
        });
        setTotal(res.count);
        setError(null);
        setLoading(false);
      })
      .catch((err) => {
        setError(friendlyError(err, 'Could not load scan logs.'));
        setLoading(false);
      })
      .finally(() => { fetchingRef.current = false; });
  };

  const loadMore = async () => {
    if (fetchingRef.current || loadingMore || reachedEnd || messages.length >= total) return;
    fetchingRef.current = true;
    setLoadingMore(true);
    try {
      const res = await api.getHistory(false, messages[messages.length - 1]?.id);
      setMessages((current) => {
        const seen = new Set(current.map((message) => message.id));
        return [...current, ...res.messages.filter((message) => !seen.has(message.id))];
      });
      setTotal(res.count);
      setReachedEnd(!res.has_more);
      setError(null);
    } catch (err) {
      setError(friendlyError(err, 'Could not load more scan logs.'));
    } finally {
      setLoadingMore(false);
      fetchingRef.current = false;
    }
  };

  useEffect(() => {
    fetchHistory(true);
    const stopPolling = pollWhileVisible(() => fetchHistory(false), 60000);
    return stopPolling;
  }, []);

  const handleClearHistory = async () => {
    if (
      !window.confirm(
        '⚠️ Are you sure you want to clear your message scan logs? Your confirmed meetings and active alarms will remain saved.'
      )
    ) {
      return;
    }

    try {
      const res = await api.clearHistory();
      setMessages([]);
      setTotal(0);
      window.dispatchEvent(new Event('cue:counts-changed'));
      showToast(res.message || 'Scan logs cleared', 'success');
    } catch (err: any) {
      showToast(friendlyError(err, 'Failed to clear scan logs'), 'error');
    }
  };

  const handleDeleteMessage = async (id: number) => {
    try {
      await api.deleteMessage(id);
      setMessages((prev) => prev.filter((m) => m.id !== id));
      setTotal((count) => Math.max(0, count - 1));
      window.dispatchEvent(new Event('cue:counts-changed'));
      showToast('Log removed', 'info');
    } catch (err: any) {
      showToast(friendlyError(err, 'Failed to delete log'), 'error');
    }
  };

  const filteredMessages = messages.filter((msg) => {
    const channel = (msg.channel || msg.source || '').toLowerCase();
    if (activeTab === 'whatsapp' && !channel.includes('whatsapp')) return false;
    if (activeTab === 'email' && !channel.includes('email')) return false;
    if (activeTab === 'direct' && !channel.includes('direct')) return false;

    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      const matchBody = (msg.body || '').toLowerCase().includes(q);
      const matchSender = (msg.sender || '').toLowerCase().includes(q);
      const matchGroup = (msg.group_name || '').toLowerCase().includes(q);
      return matchBody || matchSender || matchGroup;
    }

    return true;
  });

  return (
    <div className="cue-page space-y-5">
      <PageHeader
        eyebrow="Activity trail"
        title="Message logs"
        description="Messages Cue has scanned."
        icon={FileText}
        tone="sky"
      >
        {messages.length > 0 && (
          <button
            onClick={handleClearHistory}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-slate-100 hover:bg-rose-50 hover:text-rose-700 text-slate-700 font-semibold text-xs transition-colors"
          >
            <Trash2 className="w-3.5 h-3.5" />
            <span>Clear</span>
          </button>
        )}
      </PageHeader>

      {/* Filter Tabs & Search Bar */}
      <section className="flex flex-col items-stretch justify-between gap-4 border-b border-slate-200 pb-4 md:flex-row md:items-center">
        <div className="flex items-center gap-1 overflow-x-auto pb-1 md:pb-0">
          {[
            { id: 'all', label: 'All Channels' },
            { id: 'whatsapp', label: 'WhatsApp', icon: WhatsAppIcon },
            { id: 'email', label: 'Email', icon: EmailIcon },
            { id: 'direct', label: 'Direct Ingest' },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`px-3.5 py-1.5 rounded-xl text-xs font-bold transition-all whitespace-nowrap ${
                activeTab === tab.id
                  ? 'bg-teal-600 text-white shadow-sm'
                  : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
              }`}
            >
              {'icon' in tab && tab.icon ? <tab.icon className="mr-1.5 inline h-3.5 w-3.5" /> : null}{tab.label}
            </button>
          ))}
        </div>

        <div className="relative w-full md:w-72">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search scan logs..."
            className="w-full bg-slate-50 focus:bg-white text-slate-800 placeholder-slate-400 text-xs pl-9 pr-3.5 py-2 rounded-xl border border-slate-200 focus:border-teal-500 focus:ring-4 focus:ring-teal-500/10 outline-none transition-all font-medium"
          />
        </div>
      </section>

      {/* Messages List */}
      {messages.length < total && <p className="text-xs text-slate-500">Channel filters and search cover the {messages.length} loaded logs. Load more to include older logs.</p>}
      {error && <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-amber-50 px-4 py-3 text-sm text-amber-950"><span>{error}</span><button type="button" onClick={() => { api.retryNow(); fetchHistory(false); }} className="font-semibold underline">Retry</button></div>}
      <div className="overflow-hidden rounded-2xl bg-white px-5 shadow-sm divide-y divide-slate-100">
        {loading ? (
          Array(4)
            .fill(0)
            .map((_, i) => <TableRowSkeleton key={i} />)
        ) : filteredMessages.length > 0 ? (
          filteredMessages.map((msg) => (
            <div
              key={msg.id}
              className="py-5"
            >
              {/* Header Row */}
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-start gap-3 min-w-0 flex-1">
                  <div className="mt-0.5 flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-lg bg-slate-100 text-slate-600">
                    <ChannelIcon channel={msg.channel || msg.source} className="h-4 w-4" />
                  </div>

                  <div className="space-y-1.5 min-w-0 flex-1">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="inline-flex items-center gap-1 text-xs font-semibold text-slate-800">
                        <User className="w-3 h-3 text-slate-500" />
                        {msg.sender || 'Unknown Sender'}
                      </span>

                      {msg.group_name && (
                        <span className="inline-flex items-center gap-1 text-xs text-slate-500">
                          <Users className="w-3 h-3 text-indigo-500" />
                          {msg.group_name}
                        </span>
                      )}

                      <span className="text-[11px] font-semibold text-slate-400">
                        {msg.channel || msg.source}
                      </span>
                      {msg.capture_status === 'preview' && (
                        <span className="text-[11px] font-semibold text-amber-800">Preview only</span>
                      )}

                      {/* Extracted meetings tags */}
                      {msg.extracted_meetings &&
                        msg.extracted_meetings.map((mtg, idx) => (
                          <span
                            key={idx}
                            className="inline-flex items-center gap-1 text-[11px] font-semibold text-teal-700"
                          >
                            <Sparkles className="w-2.5 h-2.5" />
                            {mtg.keyword_display || 'Meeting'} ({mtg.event_status_display || 'Detected'})
                          </span>
                        ))}
                    </div>

                    {/* Preview snippet */}
                    <div className="truncate text-xs leading-relaxed text-slate-600">
                      {msg.body}
                    </div>
                  </div>
                </div>

                {/* Actions & Timestamp */}
                <div className="flex items-center gap-2 flex-shrink-0">
                  <div className="text-right hidden sm:block">
                    <div className="text-xs font-bold text-slate-800">
                      {msg.received_at_time_only || 'Recent'}
                    </div>
                    <div className="text-[10px] text-slate-400">
                      {msg.received_at_relative || ''}
                    </div>
                  </div>

                  <button
                    type="button"
                    onClick={() => setSelectedMessage(msg)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 font-bold text-xs transition-colors"
                  >
                    <Eye className="w-3.5 h-3.5" />
                    <span>View</span>
                  </button>

                  <button
                    onClick={() => handleDeleteMessage(msg.id)}
                    title="Delete log"
                    className="p-1.5 rounded-xl text-slate-300 hover:text-rose-600 hover:bg-rose-50 transition-colors"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            </div>
          ))
        ) : !error && (
          <div className="py-12 text-center space-y-3">
            <div className="w-14 h-14 rounded-2xl bg-slate-100 text-slate-500 flex items-center justify-center mx-auto">
              <MessageSquare className="w-7 h-7" />
            </div>
            <h2 className="text-lg font-bold text-slate-900">
              {messages.length ? 'No matching logs in loaded results' : 'No Logs Found'}
            </h2>
            <p className="text-slate-500 text-sm max-w-sm mx-auto">
              Incoming messages analyzed by Cue will be logged here with sender attributions and detection summaries.
            </p>
          </div>
        )}
      </div>
      {!reachedEnd && messages.length < total && <button type="button" disabled={loadingMore} onClick={loadMore} className="w-full rounded-lg bg-white py-3 text-sm font-semibold text-teal-800 shadow-sm hover:bg-slate-50 disabled:opacity-50">{loadingMore ? 'Loading…' : `Load more logs (${messages.length} of ${total})`}</button>}

      {/* Message Details Modal */}
      <MessageDetailsModal
        message={selectedMessage}
        isOpen={!!selectedMessage}
        onClose={() => setSelectedMessage(null)}
        onDelete={handleDeleteMessage}
      />
    </div>
  );
};
