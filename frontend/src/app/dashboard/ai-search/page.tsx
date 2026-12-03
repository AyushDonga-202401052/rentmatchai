'use client';

import React, { useState, useRef, useEffect, useCallback } from 'react';
import { useRouter } from 'next/navigation';
import {
  Sparkles,
  History,
  Plus,
  ArrowUp,
  MessageSquare,
  Trash2,
  Clock,
  PanelRightClose,
  PanelRightOpen,
  Search,
  Compass,
  Bot,
  Loader2,
  Heart,
  Check,
  BookmarkPlus,
  ExternalLink,
  HelpCircle,
  X,
} from 'lucide-react';
import { useAuth } from '@/src/context/AuthContext';
import { useProperty } from '@/src/context/PropertyContext';
import { useToast } from '@/src/components/ui/notifications';
import { PropertyService } from '@/src/services/propertyService';
import {
  AISearchService,
  type ChatMessage,
  type HistoryCategory,
  type HistoryItem,
  type ParsedSearchFilters,
} from '@/src/services/aiSearchService';
import {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
} from '@/src/components/ui/card';
import {
  MessageScrollerProvider,
  MessageScroller,
  MessageScrollerViewport,
  MessageScrollerContent,
  MessageScrollerItem,
  MessageScrollerButton,
} from '@/src/components/ui/message-scroller';
import {
  Message,
  MessageContent,
  MessageAvatar,
  MessageHeader,
} from '@/src/components/ui/message';
import { Bubble, BubbleContent } from '@/src/components/ui/bubble';
import {
  InputGroup,
  InputGroupTextarea,
  InputGroupAddon,
  InputGroupButton,
} from '@/src/components/ui/input-group';
import { Button } from '@/src/components/ui/button';
import { ScrollArea, ScrollBar } from '@/src/components/ui/scroll-area';

const WELCOME_MESSAGE: ChatMessage = {
  id: 'msg-welcome',
  role: 'assistant',
  content:
    "Hello! I'm your RentMatch AI assistant. Describe your ideal home anywhere in India—such as your preferred city or locality, monthly budget, bedrooms, or workplace commute—and I'll surface verified direct listings with zero brokerage.",
  timestamp: 'Now',
};

const SUGGESTIONS = [
  '2 BHK furnished in Bengaluru under ₹28,000',
  'What questions should I ask the landlord during my visit?',
  'Family gated apartments in Pune or Hyderabad with security',
  '3 BHK flats in Mumbai or Delhi NCR with parking',
];

function formatFilterChips(filters?: ParsedSearchFilters | null): string[] {
  if (!filters) return [];
  const chips: string[] = [];
  if (filters.bedrooms != null) chips.push(`${filters.bedrooms} BHK`);
  if (filters.property_type) chips.push(filters.property_type);
  if (filters.furnishing_status) chips.push(filters.furnishing_status);
  if (filters.budget_max != null) chips.push(`Under ₹${Number(filters.budget_max).toLocaleString('en-IN')}`);
  if (filters.budget_min != null) chips.push(`From ₹${Number(filters.budget_min).toLocaleString('en-IN')}`);
  for (const loc of filters.localities.slice(0, 3)) {
    chips.push(loc);
  }
  if (
    filters.city &&
    !filters.localities.some((loc) => loc.toLowerCase() === filters.city?.toLowerCase())
  ) {
    chips.push(filters.city);
  }
  return chips;
}

export default function AISearchPage() {
  const router = useRouter();
  const { user, token, isLister, loading: authLoading } = useAuth();
  const { properties, isSaved, toggleSave } = useProperty();
  const { notify } = useToast();

  const [messages, setMessages] = useState<ChatMessage[]>([WELCOME_MESSAGE]);
  const [inputValue, setInputValue] = useState('');
  const [isTyping, setIsTyping] = useState(false);
  const [historyItems, setHistoryItems] = useState<HistoryItem[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [activeHistoryId, setActiveHistoryId] = useState<string>('');
  const [historySearch, setHistorySearch] = useState('');
  const [isHistoryOpen, setIsHistoryOpen] = useState(false);
  const [focusedPropertyId, setFocusedPropertyId] = useState<string | null>(null);
  const [savedQuestionMap, setSavedQuestionMap] = useState<Record<string, Record<string, true>>>({});
  const [savingQuestionKey, setSavingQuestionKey] = useState<string | null>(null);

  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const loadedQuestionPropsRef = useRef<Set<string>>(new Set());
  const localMsgSeqRef = useRef(0);

  useEffect(() => {
    if (!authLoading && isLister) {
      router.replace('/dashboard');
    }
  }, [authLoading, isLister, router]);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    if (window.innerWidth >= 1024) {
      setIsHistoryOpen(true);
    }
    const pid = new URLSearchParams(window.location.search).get('propertyId');
    if (pid) {
      setFocusedPropertyId(pid);
      textareaRef.current?.focus();
    }
  }, []);

  useEffect(() => {
    if (!token) {
      loadedQuestionPropsRef.current.clear();
      setSavedQuestionMap({});
      return;
    }
    const propertyIds = Array.from(
      new Set(
        messages
          .map((m) => (m.visit_questions?.shortlisted ? m.visit_questions.property_id : null))
          .filter((pid): pid is string => Boolean(pid)),
      ),
    );
    for (const pid of propertyIds) {
      if (loadedQuestionPropsRef.current.has(pid)) continue;
      loadedQuestionPropsRef.current.add(pid);
      void PropertyService.getSavedVisitQuestions(token, pid)
        .then((items) => {
          const textMap: Record<string, true> = {};
          for (const item of items) textMap[item.question_text] = true;
          setSavedQuestionMap((prev) => ({ ...prev, [pid]: { ...(prev[pid] || {}), ...textMap } }));
        })
        .catch(() => {
          loadedQuestionPropsRef.current.delete(pid);
        });
    }
  }, [messages, token]);

  const loadHistory = useCallback(async () => {
    if (!token || isLister) return;
    setHistoryLoading(true);
    try {
      const items = await AISearchService.listHistory(token);
      setHistoryItems(items);
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : 'Could not load search history.';
      notify.error(message, 'History Error');
    } finally {
      setHistoryLoading(false);
    }
  }, [token, notify]);

  useEffect(() => {
    void loadHistory();
  }, [loadHistory]);

  const handleSendMessage = async (textToSend?: string, overridePropertyId?: string | null) => {
    const text = (textToSend ?? inputValue).trim();
    if (!text || isTyping) return;
    if (!token) {
      notify.error('Please sign in to use RentmatchAI.', 'Authentication Required');
      return;
    }

    const targetPropertyId = overridePropertyId !== undefined ? overridePropertyId : focusedPropertyId;
    localMsgSeqRef.current += 1;
    const tempUserId = `msg-user-${localMsgSeqRef.current}`;
    const currentTime = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

    const optimisticUserMsg: ChatMessage = {
      id: tempUserId,
      role: 'user',
      content: text,
      timestamp: currentTime,
    };

    setMessages((prev) => [...prev, optimisticUserMsg]);
    setInputValue('');
    if (overridePropertyId === undefined && focusedPropertyId) {
      setFocusedPropertyId(null);
    }
    setIsTyping(true);

    try {
      const result = await AISearchService.query(token, text, activeHistoryId || null, targetPropertyId);
      setActiveHistoryId(result.session.id);

      setMessages((prev) => [
        ...prev.filter((m) => m.id !== tempUserId),
        result.user_message,
        result.assistant_message,
      ]);

      setHistoryItems((prev) => [
        result.session,
        ...prev.filter((item) => item.id !== result.session.id),
      ]);
    } catch (error: unknown) {
      const errMsg = error instanceof Error ? error.message : 'Failed to process RentmatchAI query.';
      notify.error(errMsg, 'RentmatchAI Error');
      setMessages((prev) => [
        ...prev,
        {
          id: `msg-err-${Date.now()}`,
          role: 'assistant',
          content: `Sorry, I couldn't complete that search right now (${errMsg}). Please try again.`,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        },
      ]);
    } finally {
      setIsTyping(false);
    }
  };

  const handleSaveQuestion = async (propertyId: string, questionText: string) => {
    if (!token) {
      notify.error('Please sign in to save visit questions.', 'Authentication Required');
      return;
    }
    const key = `${propertyId}::${questionText}`;
    setSavingQuestionKey(key);
    try {
      const savedList = await PropertyService.saveVisitQuestions(token, propertyId, [questionText]);
      const nextMap: Record<string, true> = {};
      for (const item of savedList) nextMap[item.question_text] = true;
      nextMap[questionText] = true;
      setSavedQuestionMap((prev) => ({
        ...prev,
        [propertyId]: { ...(prev[propertyId] || {}), ...nextMap },
      }));
      notify.success('Question saved! View it anytime on the property info page.', 'Question Saved');
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : 'Failed to save visit question.';
      notify.error(message, 'Save Question Error');
    } finally {
      setSavingQuestionKey((current) => (current === key ? null : current));
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      void handleSendMessage();
    }
  };

  const handleSelectHistory = async (item: HistoryItem) => {
    if (!token) return;
    if (typeof window !== 'undefined' && window.innerWidth < 768) {
      setIsHistoryOpen(false);
    }
    setActiveHistoryId(item.id);
    setIsTyping(true);
    try {
      const detail = await AISearchService.getSession(token, item.id);
      setMessages(detail.messages.length > 0 ? detail.messages : [WELCOME_MESSAGE]);
    } catch (error: unknown) {
      const errMsg = error instanceof Error ? error.message : 'Failed to load saved search session.';
      notify.error(errMsg, 'History Load Error');
    } finally {
      setIsTyping(false);
    }
  };

  const handleNewChat = () => {
    setActiveHistoryId('');
    localMsgSeqRef.current += 1;
    setMessages([
      {
        ...WELCOME_MESSAGE,
        id: `new-${localMsgSeqRef.current}`,
        content:
          "Ready for a new search! Tell me your target city or locality in India, budget, preferred bedrooms, or specific requirements.",
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      },
    ]);
    textareaRef.current?.focus();
  };

  const handleDeleteHistory = async (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    if (!token) return;
    try {
      await AISearchService.deleteSession(token, id);
      setHistoryItems((prev) => prev.filter((item) => item.id !== id));
      if (activeHistoryId === id) {
        handleNewChat();
      }
    } catch (error: unknown) {
      const errMsg = error instanceof Error ? error.message : 'Failed to delete search entry.';
      notify.error(errMsg, 'Delete Error');
    }
  };

  const handleClearAllHistory = async () => {
    if (!token || historyItems.length === 0) return;
    try {
      await AISearchService.clearHistory(token);
      setHistoryItems([]);
      handleNewChat();
      notify.success('Search history cleared.', 'Cleared');
    } catch (error: unknown) {
      const errMsg = error instanceof Error ? error.message : 'Failed to clear search history.';
      notify.error(errMsg, 'Clear Error');
    }
  };

  const filteredHistory = historyItems.filter(
    (item) =>
      item.title.toLowerCase().includes(historySearch.toLowerCase()) ||
      item.preview_prompt.toLowerCase().includes(historySearch.toLowerCase())
  );

  const categories: HistoryCategory[] = [
    'Today',
    'Yesterday',
    'Previous 7 Days',
    'Older',
  ];

  if (authLoading || isLister) {
    return null;
  }

  return (
    <div className="h-full w-full flex relative overflow-hidden bg-background text-foreground select-none transition-colors duration-200">
      {/* Center Chat Thread Area */}
      <div className="flex-1 flex flex-col h-full min-w-0 relative bg-background transition-colors duration-200">
        {/* Sub-header inside Chat Pane */}
        <div className="h-12 border-b border-zinc-200 dark:border-zinc-800/80 px-4 sm:px-6 flex items-center justify-between bg-white/80 dark:bg-zinc-900/40 backdrop-blur-xs shrink-0 transition-colors duration-200">
          <div className="flex items-center gap-2 text-xs">
          
          </div>

          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="sm"
              onClick={handleNewChat}
              className="text-xs text-zinc-600 hover:text-zinc-900 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:text-white dark:hover:bg-zinc-800/80 h-8 gap-1.5 cursor-pointer"
            >
              <Plus size={14} />
              <span className="hidden sm:inline">New Search</span>
            </Button>

            <Button
              variant="ghost"
              size="icon-sm"
              onClick={() => setIsHistoryOpen(!isHistoryOpen)}
              className="text-zinc-500 hover:text-zinc-900 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:text-white dark:hover:bg-zinc-800/80 cursor-pointer"
              aria-label={isHistoryOpen ? 'Collapse history' : 'Expand history'}
              title={isHistoryOpen ? 'Hide search history' : 'Show search history'}
            >
              {isHistoryOpen ? <PanelRightClose size={16} /> : <PanelRightOpen size={16} />}
            </Button>
          </div>
        </div>

        {/* Message Scroller Container */}
        <div className="flex-1 min-h-0 relative">
          <MessageScrollerProvider autoScroll>
            <MessageScroller className="h-full">
              <MessageScrollerViewport className="p-4 sm:p-6 lg:p-8">
                <MessageScrollerContent className="max-w-3xl mx-auto space-y-6 pb-4">
                  {messages.map((msg) => {
                    const filterChips =
                      msg.role === 'assistant' && msg.parsed_filters?.intent !== 'visit_questions'
                        ? formatFilterChips(msg.parsed_filters)
                        : [];
                    const sortedProperties = msg.properties
                      ? [...msg.properties].sort((a, b) => b.matchScore - a.matchScore || a.monthly_rent - b.monthly_rent)
                      : [];
                    const vq = msg.role === 'assistant' ? msg.visit_questions : null;
                    const hasEmptySearchResults =
                      msg.role === 'assistant' &&
                      Boolean(msg.parsed_filters) &&
                      msg.parsed_filters?.intent !== 'visit_questions' &&
                      !vq &&
                      sortedProperties.length === 0;
                    return (
                      <MessageScrollerItem key={msg.id} messageId={msg.id} scrollAnchor>
                        <Message align={msg.role === 'user' ? 'end' : 'start'}>
                          {/* Avatar */}
                          <MessageAvatar
                            className={`size-8 text-xs font-semibold ${
                              msg.role === 'user'
                                ? 'bg-zinc-900 text-white dark:bg-white dark:text-zinc-900'
                                : 'bg-white text-zinc-800 border-zinc-200 dark:bg-zinc-800 dark:text-zinc-200 dark:border-zinc-700/80 shadow-xs'
                            }`}
                          >
                            {msg.role === 'user' ? (
                              <span>{user?.firstName?.[0] || 'U'}</span>
                            ) : (
                              <Bot size={15} className="text-zinc-700 dark:text-zinc-300" />
                            )}
                          </MessageAvatar>

                          {/* Content */}
                          <MessageContent>
                            <MessageHeader>
                              <span className="text-[11px] font-semibold text-zinc-600 dark:text-zinc-400">
                                {msg.role === 'user' ? 'You' : 'RentMatch AI'}
                              </span>
                              <span className="text-[10px] text-zinc-400 dark:text-zinc-500 ml-2">
                                {msg.timestamp}
                              </span>
                            </MessageHeader>

                            <Bubble
                              align={msg.role === 'user' ? 'end' : 'start'}
                              variant={msg.role === 'user' ? 'default' : 'muted'}
                              className="max-w-[85%] sm:max-w-[78%]"
                            >
                              <BubbleContent
                                className={`p-3.5 text-xs sm:text-sm leading-relaxed rounded-2xl select-text ${
                                  msg.role === 'user'
                                    ? 'bg-zinc-900 text-white dark:bg-white dark:text-zinc-900 shadow-sm'
                                    : 'bg-white dark:bg-zinc-900 border border-zinc-200/90 dark:border-zinc-800 text-zinc-800 dark:text-zinc-200 shadow-xs'
                                }`}
                              >
                                {msg.content}

                                {/* Understood Filters */}
                                {filterChips.length > 0 && (
                                  <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                                    <span className="text-[10px] font-medium text-zinc-400 dark:text-zinc-500 mr-0.5">
                                      Filters:
                                    </span>
                                    {filterChips.map((chip, cIdx) => (
                                      <span
                                        key={cIdx}
                                        className="text-[10px] font-medium px-2 py-0.5 rounded-md bg-zinc-100 text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300 border border-zinc-200/80 dark:border-zinc-700/60"
                                      >
                                        {chip}
                                      </span>
                                    ))}
                                  </div>
                                )}

                                {/* Property Cards */}
                                {sortedProperties.length > 0 && (
                                  <div className="mt-3.5 pt-3 border-t border-zinc-100 dark:border-zinc-800/80 space-y-2.5">
                                    <div className="flex items-center justify-between text-[10px] font-medium text-zinc-500 dark:text-zinc-400">
                                      <span>
                                        {sortedProperties.length} matching {sortedProperties.length === 1 ? 'property' : 'properties'} (&gt;50% match)
                                      </span>
                                      <span>Sorted by highest match</span>
                                    </div>
                                    {sortedProperties.map((prop, idx) => (
                                      <div
                                        key={prop.id || idx}
                                        onClick={() => prop.id && router.push(`/properties/${prop.id}`)}
                                        className={`p-3 rounded-xl bg-zinc-50 dark:bg-zinc-950/70 border border-zinc-200/90 dark:border-zinc-800/90 hover:border-zinc-300 dark:hover:border-zinc-700 transition-colors flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 sm:gap-3 shadow-2xs ${
                                          prop.id ? 'cursor-pointer' : ''
                                        }`}
                                      >
                                        <div className="min-w-0">
                                          <div className="flex items-center gap-2">
                                            <span className="font-semibold text-xs sm:text-sm text-zinc-900 dark:text-white truncate">
                                              {prop.title}
                                            </span>
                                            {prop.badge && (
                                              <span className="text-[9px] uppercase font-bold tracking-wider px-1.5 py-0.5 rounded bg-zinc-900 text-white dark:bg-white dark:text-zinc-900 shrink-0">
                                                {prop.badge}
                                              </span>
                                            )}
                                          </div>
                                          <div className="text-[11px] text-zinc-500 dark:text-zinc-400 truncate mt-0.5">
                                            {prop.location}
                                          </div>
                                          <div className="text-[11px] font-medium text-zinc-700 dark:text-zinc-300 mt-1">
                                            {prop.beds}
                                          </div>
                                        </div>

                                        <div className="text-left sm:text-right shrink-0 gap-1.5 flex flex-row sm:flex-col items-center sm:items-end justify-between w-full sm:w-auto">
                                          <div className="flex items-center gap-1.5">
                                            <div className="text-xs sm:text-sm font-bold text-zinc-900 dark:text-white tabular-nums">
                                              {prop.price}
                                            </div>
                                            {prop.id && (
                                              <Button
                                                type="button"
                                                variant={isSaved(prop.id) ? 'default' : 'outline'}
                                                size="icon-xs"
                                                onClick={(e) => {
                                                  e.stopPropagation();
                                                  toggleSave(prop.id);
                                                }}
                                                aria-label={isSaved(prop.id) ? 'Remove from shortlist' : 'Save to shortlist'}
                                                title={isSaved(prop.id) ? 'Saved to shortlist' : 'Save to shortlist'}
                                                className="cursor-pointer"
                                              >
                                                <Heart size={12} fill={isSaved(prop.id) ? 'currentColor' : 'none'} />
                                              </Button>
                                            )}
                                          </div>
                                          <div className="flex items-center flex-wrap gap-1.5 justify-end">
                                            {prop.semanticScore != null && (
                                              <div className="inline-flex items-center px-2 py-0.5 rounded-md bg-violet-500/10 text-violet-700 dark:text-violet-400 border border-violet-500/20 text-[11px] font-medium tabular-nums">
                                                Semantic: {prop.semanticScore}%
                                              </div>
                                            )}
                                            <div className="inline-flex items-center px-2 py-0.5 rounded-md bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 border border-emerald-500/20 text-[11px] font-semibold tabular-nums">
                                              Match: {prop.matchScore}%
                                            </div>
                                          </div>
                                        </div>
                                      </div>
                                    ))}
                                  </div>
                                )}

                                {/* AI Visit Questions (for shortlisted properties) */}
                                {vq && vq.shortlisted && vq.property_id && vq.questions.length > 0 && (
                                  <Card size="sm" className="mt-3.5 bg-zinc-50/80 dark:bg-zinc-950/60">
                                    <CardHeader className="pb-2">
                                      <div className="flex items-center justify-between gap-2 flex-wrap">
                                        <CardTitle className="text-xs sm:text-sm flex items-center gap-1.5">
                                          <HelpCircle size={14} className="shrink-0" />
                                          <span>Landlord Visit Questions</span>
                                        </CardTitle>
                                        <Button
                                          type="button"
                                          variant="link"
                                          size="xs"
                                          onClick={() => router.push(`/properties/${vq.property_id}`)}
                                          className="h-auto p-0 text-[11px] cursor-pointer"
                                        >
                                          <span>View saved on Property Info</span>
                                          <ExternalLink size={11} />
                                        </Button>
                                      </div>
                                      {vq.property_title && (
                                        <CardDescription className="text-[11px]">
                                          For shortlisted property: <span className="font-medium text-foreground">{vq.property_title}</span>
                                        </CardDescription>
                                      )}
                                    </CardHeader>
                                    <CardContent className="space-y-2">
                                      {vq.questions.map((question, qIdx) => {
                                        const pid = vq.property_id!;
                                        const isQuestionSaved = Boolean(savedQuestionMap[pid]?.[question]);
                                        const isSaving = savingQuestionKey === `${pid}::${question}`;
                                        return (
                                          <div
                                            key={`${pid}-${qIdx}`}
                                            className="flex items-start justify-between gap-2.5 rounded-lg border border-border bg-background p-2.5 text-xs"
                                          >
                                            <span className="leading-relaxed text-foreground flex-1">
                                              {question}
                                            </span>
                                            <Button
                                              type="button"
                                              size="xs"
                                              variant={isQuestionSaved ? 'secondary' : 'default'}
                                              disabled={isQuestionSaved || isSaving}
                                              onClick={() => void handleSaveQuestion(pid, question)}
                                              className="shrink-0 cursor-pointer"
                                            >
                                              {isSaving ? (
                                                <Loader2 size={12} className="animate-spin" />
                                              ) : isQuestionSaved ? (
                                                <Check size={12} />
                                              ) : (
                                                <BookmarkPlus size={12} />
                                              )}
                                              <span>{isSaving ? 'Saving' : isQuestionSaved ? 'Saved' : 'Save'}</span>
                                            </Button>
                                          </div>
                                        );
                                      })}
                                    </CardContent>
                                  </Card>
                                )}

                                {/* Non-shortlisted Property Prompt Gate */}
                                {vq && !vq.shortlisted && vq.property_id && (
                                  <Card size="sm" className="mt-3.5 bg-zinc-50/80 dark:bg-zinc-950/60">
                                    <CardContent className="flex flex-wrap items-center justify-between gap-2.5 pt-1">
                                      <div className="min-w-0">
                                        <p className="text-xs font-semibold text-foreground truncate">
                                          {vq.property_title || 'Selected property'}
                                        </p>
                                        <p className="text-[11px] text-muted-foreground">
                                          {isSaved(vq.property_id)
                                            ? 'Now shortlisted! Ask again to generate landlord visit questions.'
                                            : 'Save this property to your shortlist to generate visit questions.'}
                                        </p>
                                      </div>
                                      <div className="flex items-center gap-1.5">
                                        <Button
                                          type="button"
                                          size="xs"
                                          variant={isSaved(vq.property_id) ? 'outline' : 'default'}
                                          onClick={() => {
                                            if (isSaved(vq.property_id!)) {
                                              void handleSendMessage(
                                                `What questions should I ask the landlord for ${vq.property_title || 'this property'}?`,
                                                vq.property_id,
                                              );
                                            } else {
                                              toggleSave(vq.property_id!);
                                            }
                                          }}
                                          className="cursor-pointer"
                                        >
                                          <Heart size={12} fill={isSaved(vq.property_id) ? 'currentColor' : 'none'} />
                                          <span>{isSaved(vq.property_id) ? 'Ask again' : 'Save to shortlist'}</span>
                                        </Button>
                                      </div>
                                    </CardContent>
                                  </Card>
                                )}

                                {/* Multiple Shortlisted Candidates Picker */}
                                {vq && !vq.shortlisted && vq.candidates && vq.candidates.length > 0 && (
                                  <div className="mt-3 pt-3 border-t border-zinc-100 dark:border-zinc-800/80 flex flex-wrap gap-2">
                                    {vq.candidates.map((cand) => (
                                      <Button
                                        key={cand.id}
                                        type="button"
                                        variant="outline"
                                        size="xs"
                                        disabled={isTyping}
                                        onClick={() =>
                                          void handleSendMessage(
                                            `What questions should I ask the landlord for ${cand.title}?`,
                                            cand.id,
                                          )
                                        }
                                        className="cursor-pointer"
                                      >
                                        <HelpCircle size={12} />
                                        <span className="truncate max-w-44">{cand.title}</span>
                                        <span className="text-muted-foreground">({cand.price})</span>
                                      </Button>
                                    ))}
                                  </div>
                                )}

                                {/* Empty Search Results (>50% threshold) */}
                                {hasEmptySearchResults && (
                                  <div className="mt-3.5 pt-3 border-t border-zinc-100 dark:border-zinc-800/80">
                                    <div className="p-3 rounded-xl bg-zinc-50 dark:bg-zinc-950/70 border border-dashed border-zinc-200 dark:border-zinc-800 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                                      <div className="min-w-0">
                                        <p className="text-xs font-semibold text-zinc-800 dark:text-zinc-200">
                                          No listings scored above 50% match
                                        </p>
                                        <p className="text-[11px] text-zinc-500 dark:text-zinc-400 mt-0.5">
                                          Try relaxing your budget, locality, or bedroom count and search again.
                                        </p>
                                      </div>
                                      <Button
                                        type="button"
                                        variant="outline"
                                        size="xs"
                                        onClick={handleNewChat}
                                        className="shrink-0 text-[11px] h-7 cursor-pointer"
                                      >
                                        New Search
                                      </Button>
                                    </div>
                                  </div>
                                )}
                              </BubbleContent>
                            </Bubble>
                          </MessageContent>
                        </Message>
                      </MessageScrollerItem>
                    );
                  })}

                  {/* Typing Indicator */}
                  {isTyping && (
                    <Message align="start">
                      <MessageAvatar className="size-8 bg-white dark:bg-zinc-800 border border-zinc-200 dark:border-zinc-700/80 shadow-xs">
                        <Bot size={15} className="text-zinc-600 dark:text-zinc-400" />
                      </MessageAvatar>
                      <MessageContent>
                        <Bubble variant="muted">
                          <BubbleContent className="p-3 bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-2xl shadow-xs">
                            <div className="flex items-center gap-1.5 py-1 px-1">
                              <span className="size-1.5 rounded-full bg-zinc-400 dark:bg-zinc-600 animate-bounce [animation-delay:-0.3s]" />
                              <span className="size-1.5 rounded-full bg-zinc-400 dark:bg-zinc-600 animate-bounce [animation-delay:-0.15s]" />
                              <span className="size-1.5 rounded-full bg-zinc-400 dark:bg-zinc-600 animate-bounce" />
                            </div>
                          </BubbleContent>
                        </Bubble>
                      </MessageContent>
                    </Message>
                  )}
                </MessageScrollerContent>
              </MessageScrollerViewport>
              <MessageScrollerButton />
            </MessageScroller>
          </MessageScrollerProvider>
        </div>

        {/* Input & Suggestions Footer Area */}
        <div className="p-4 sm:p-6 pt-0 pb-[calc(1rem+env(safe-area-inset-bottom,0px))] sm:pb-6 border-t border-border bg-card/90 backdrop-blur-md shrink-0 transition-colors duration-200">
          <div className="max-w-3xl mx-auto space-y-3">
            {/* Focused Property Pill when navigated from Property Info */}
            {focusedPropertyId && (
              <div className="flex items-center justify-between gap-2 rounded-lg border border-border bg-muted/50 px-3 py-1.5 text-xs">
                <span className="truncate text-muted-foreground">
                  Asking visit questions for:{' '}
                  <strong className="text-foreground">
                    {properties.find((p) => String(p.id) === String(focusedPropertyId))?.title || 'Shortlisted property'}
                  </strong>
                </span>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-xs"
                  onClick={() => setFocusedPropertyId(null)}
                  aria-label="Clear selected property"
                  className="cursor-pointer"
                >
                  <X size={12} />
                </Button>
              </div>
            )}

            {/* Quick Suggestions Chips */}
            {messages.length <= 3 && (
              <ScrollArea className="w-full whitespace-nowrap py-1">
                <div className="flex items-center gap-1.5 pb-1">
                  <span className="text-[10px] font-semibold text-zinc-400 dark:text-zinc-500 uppercase tracking-wider shrink-0 flex items-center gap-1 mr-1">
                    <Compass size={12} />
                    Suggested:
                  </span>
                  {SUGGESTIONS.map((item, idx) => (
                    <button
                      key={idx}
                      type="button"
                      onClick={() => void handleSendMessage(item)}
                      disabled={isTyping}
                      className="shrink-0 text-[11px] px-2.5 py-1 rounded-lg bg-zinc-50 hover:bg-zinc-100 border border-zinc-200/90 dark:bg-zinc-900 dark:border-zinc-800 dark:hover:border-zinc-700 hover:text-zinc-900 dark:hover:text-white text-zinc-700 dark:text-zinc-300 transition-colors cursor-pointer shadow-2xs active:scale-95 touch-manipulation disabled:opacity-50"
                    >
                      {item}
                    </button>
                  ))}
                </div>
                <ScrollBar orientation="horizontal" />
              </ScrollArea>
            )}

            {/* InputGroup with Textarea */}
            <InputGroup className="bg-white dark:bg-zinc-900/90 border border-zinc-200 dark:border-zinc-800 rounded-2xl p-2 transition-all shadow-lg outline-none focus:outline-none focus:ring-0 focus-within:ring-0 focus-within:border-zinc-300 dark:focus-within:border-zinc-700 focus-visible:ring-0 focus-visible:outline-none has-[[data-slot=input-group-control]:focus-visible]:ring-0 has-[[data-slot=input-group-control]:focus-visible]:border-zinc-300 dark:has-[[data-slot=input-group-control]:focus-visible]:border-zinc-700">
              <InputGroupTextarea
                ref={textareaRef}
                placeholder="Ask RentMatch AI to find homes across India, compare neighborhoods, or get landlord visit questions for shortlisted properties..."
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                onKeyDown={handleKeyDown}
                className="text-base sm:text-sm text-zinc-900 dark:text-zinc-100 placeholder-zinc-400 dark:placeholder-zinc-500 min-h-12 max-h-36 py-1 px-2 resize-none outline-none focus:outline-none focus:ring-0 focus-visible:ring-0 focus-visible:outline-none ring-0"
              />

              <InputGroupAddon
                align="block-end"
                className="flex items-center justify-between border-t border-zinc-100 dark:border-zinc-800/80 pt-2 px-1 text-xs"
              >
                <div className="flex items-center gap-2 text-zinc-500">
                  <span className="inline-flex items-center gap-1 text-[11px] font-medium text-zinc-600 dark:text-zinc-400">
                    <Sparkles size={12} className="text-zinc-700 dark:text-zinc-300" />
                    <span>RentMatch Search v2</span>
                  </span>
                  <span className="hidden sm:inline text-zinc-300 dark:text-zinc-700">•</span>
                  <span className="hidden sm:inline text-[10px] text-zinc-400 dark:text-zinc-500">
                    Press <kbd className="px-1 py-0.5 rounded bg-zinc-100 text-zinc-600 border border-zinc-200 dark:bg-zinc-800 dark:text-zinc-400 dark:border-zinc-700 font-mono text-[9px]">Enter</kbd> to send
                  </span>
                </div>

                <div className="flex items-center gap-1.5">
                  <InputGroupButton
                    size="icon-xs"
                    variant="default"
                    onClick={() => void handleSendMessage()}
                    disabled={!inputValue.trim() || isTyping}
                    className="size-7 rounded-xl bg-zinc-900 hover:bg-zinc-800 dark:bg-white dark:hover:bg-zinc-100 disabled:bg-zinc-100 dark:disabled:bg-zinc-800 disabled:text-zinc-400 dark:disabled:text-zinc-600 text-white dark:text-zinc-900 flex items-center justify-center transition-all cursor-pointer shadow-xs active:scale-[0.98]"
                    aria-label="Send message"
                  >
                    <ArrowUp size={14} strokeWidth={2.5} />
                  </InputGroupButton>
                </div>
              </InputGroupAddon>
            </InputGroup>
          </div>
        </div>
      </div>

      {/* Mobile Backdrop for History Drawer */}
      {isHistoryOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/40 backdrop-blur-[1px] md:hidden"
          onClick={() => setIsHistoryOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Right Side: Search History Sidebar (Overlay drawer on < md, docked column on >= md) */}
      {isHistoryOpen && (
        <aside className="fixed inset-y-0 right-0 z-40 md:relative md:inset-auto md:z-auto w-72 max-w-[85vw] xl:w-80 h-full border-l border-zinc-200 dark:border-zinc-800/80 bg-white/95 dark:bg-zinc-950/95 md:dark:bg-zinc-950/60 backdrop-blur-md flex flex-col shrink-0 animate-in slide-in-from-right duration-200 transition-colors shadow-2xl md:shadow-none">
          {/* History Header */}
          <div className="p-4 border-b border-zinc-200 dark:border-zinc-800/80 flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 min-w-0">
              <History size={16} className="text-zinc-700 dark:text-zinc-300 shrink-0" />
              <span className="font-semibold text-sm text-zinc-900 dark:text-white truncate">Search History</span>
            </div>
            <div className="flex items-center gap-1.5 shrink-0">
              <Button
                variant="outline"
                size="xs"
                onClick={handleNewChat}
                className="text-[11px] h-7 gap-1 border-zinc-200 hover:bg-zinc-100 text-zinc-700 hover:text-zinc-900 dark:border-zinc-800 dark:hover:bg-zinc-800/80 dark:text-zinc-300 dark:hover:text-white cursor-pointer"
              >
                <Plus size={12} />
                <span>New</span>
              </Button>
              <Button
                variant="ghost"
                size="icon-xs"
                onClick={() => setIsHistoryOpen(false)}
                className="md:hidden text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white cursor-pointer"
                aria-label="Close history"
              >
                <X size={14} />
              </Button>
            </div>
          </div>

          {/* Search filter in history */}
          <div className="p-3 border-b border-zinc-100 dark:border-zinc-800/60">
            <div className="relative">
              <Search size={13} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-zinc-400 dark:text-zinc-500 pointer-events-none" />
              <input
                type="text"
                placeholder="Search history..."
                value={historySearch}
                onChange={(e) => setHistorySearch(e.target.value)}
                className="w-full bg-zinc-50 dark:bg-zinc-900/90 border border-zinc-200 dark:border-zinc-800 rounded-lg pl-8 pr-2.5 py-1.5 text-xs text-zinc-900 dark:text-zinc-200 placeholder-zinc-400 dark:placeholder-zinc-500 outline-none focus:outline-none focus:ring-0 focus-visible:ring-0 focus-visible:outline-none focus:border-zinc-300 dark:focus:border-zinc-700 transition-colors"
              />
            </div>
          </div>

          {/* History Item List */}
          <ScrollArea className="flex-1 p-3">
            <div className="space-y-4 pr-2">
              {historyLoading ? (
                <div className="text-center py-8 text-zinc-400 dark:text-zinc-500 text-xs flex flex-col items-center gap-2">
                  <Loader2 size={18} className="animate-spin opacity-70" />
                  <span>Loading saved searches...</span>
                </div>
              ) : (
                <>
                  {categories.map((category) => {
                    const items = filteredHistory.filter((item) => item.category === category);
                    if (items.length === 0) return null;

                    return (
                      <div key={category} className="space-y-1">
                        <div className="px-2 py-1 text-[10px] font-bold text-zinc-400 dark:text-zinc-500 uppercase tracking-wider">
                          {category}
                        </div>
                        {items.map((item) => {
                          const isActive = activeHistoryId === item.id;
                          return (
                            <div
                              key={item.id}
                              onClick={() => void handleSelectHistory(item)}
                              className={`group relative flex items-center justify-between p-2.5 rounded-xl text-xs transition-colors cursor-pointer ${
                                isActive
                                  ? 'bg-zinc-100 text-zinc-900 font-medium border border-zinc-200/90 dark:bg-zinc-800/90 dark:text-white dark:border-zinc-700/50 shadow-2xs'
                                  : 'text-zinc-600 hover:text-zinc-900 hover:bg-zinc-50 dark:text-zinc-400 dark:hover:text-zinc-200 dark:hover:bg-zinc-900/70 border border-transparent'
                              }`}
                            >
                              <div className="flex items-center gap-2.5 min-w-0 pr-2">
                                <MessageSquare
                                  size={14}
                                  className={`shrink-0 ${
                                    isActive
                                      ? 'text-zinc-900 dark:text-white'
                                      : 'text-zinc-400 dark:text-zinc-500 group-hover:text-zinc-700 dark:group-hover:text-zinc-300'
                                  }`}
                                />
                                <div className="min-w-0">
                                  <p className="truncate text-xs font-medium">{item.title}</p>
                                  <p className="text-[10px] text-zinc-400 dark:text-zinc-500 truncate mt-0.5">
                                    {item.timestamp}
                                  </p>
                                </div>
                              </div>

                              <button
                                type="button"
                                onClick={(e) => void handleDeleteHistory(e, item.id)}
                                className="opacity-75 md:opacity-0 md:group-hover:opacity-100 p-1 rounded-md text-zinc-400 hover:text-rose-600 dark:text-zinc-500 dark:hover:text-rose-400 hover:bg-zinc-200/60 dark:hover:bg-zinc-800 transition-all cursor-pointer"
                                aria-label="Delete history entry"
                                title="Delete"
                              >
                                <Trash2 size={12} />
                              </button>
                            </div>
                          );
                        })}
                      </div>
                    );
                  })}

                  {filteredHistory.length === 0 && (
                    <div className="text-center py-8 text-zinc-400 dark:text-zinc-500 text-xs">
                      <Clock size={20} className="mx-auto mb-2 opacity-50" />
                      {historySearch.trim()
                        ? `No searches matching "${historySearch}"`
                        : 'No saved searches yet'}
                    </div>
                  )}
                </>
              )}
            </div>
          </ScrollArea>

          {/* History Footer */}
          <div className="p-3 border-t border-zinc-200 dark:border-zinc-800/80 text-[11px] text-zinc-500 flex items-center justify-between">
            <span>{historyItems.length} saved searches</span>
            <button
              type="button"
              onClick={() => void handleClearAllHistory()}
              disabled={historyItems.length === 0}
              className="hover:text-zinc-800 dark:hover:text-zinc-300 transition-colors cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
            >
              Clear All
            </button>
          </div>
        </aside>
      )}
    </div>
  );
}
