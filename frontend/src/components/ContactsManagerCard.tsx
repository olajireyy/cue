import React, { useState, useEffect, useRef } from 'react';
import {
  Users,
  Upload,
  UserPlus,
  Trash2,
  Search,
  Check,
  X,
  Loader2,
  FileText,
  Phone,
  ChevronDown,
  ChevronUp,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';
import { api } from '../services/api';
import { ContactAlias } from '../types';
import { useToast } from '../hooks/useToast';
import { friendlyError } from '../services/friendlyError';

export const ContactsManagerCard: React.FC = () => {
  const [isCollapsed, setIsCollapsed] = useState(true);
  const [contacts, setContacts] = useState<ContactAlias[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');

  // Manual Add Form
  const [isAddingManual, setIsAddingManual] = useState(false);
  const [manualName, setManualName] = useState('');
  const [manualPhone, setManualPhone] = useState('');
  const [savingManual, setSavingManual] = useState(false);

  // VCF Preview Modal/State
  const [vcfPreviewOpen, setVcfPreviewOpen] = useState(false);
  const [parsedVcfContacts, setParsedVcfContacts] = useState<Array<{ name: string; phone: string }>>([]);
  const [selectedVcfIndices, setSelectedVcfIndices] = useState<Set<number>>(new Set());
  const [importingVcf, setImportingVcf] = useState(false);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const { showToast } = useToast();

  const loadContacts = (q?: string, targetPage = 1) => {
    setLoading(true);
    api
      .getContacts({ q: q || undefined, page: targetPage, page_size: 25 })
      .then((res) => {
        setContacts(res.contacts || []);
        setTotalCount(res.total_count ?? (res.contacts || []).length);
        setTotalPages(res.total_pages || 1);
        setPage(res.page || targetPage);
        setLoading(false);
      })
      .catch(() => setLoading(false));
  };

  useEffect(() => {
    setPage(1);
    loadContacts(searchQuery, 1);
  }, [searchQuery]);

  const handleManualSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!manualName.trim() || !manualPhone.trim()) return;

    setSavingManual(true);
    try {
      const res = await api.saveContact({
        display_name: manualName.trim(),
        phone_number: manualPhone.trim(),
      });
      if (res.success) {
        showToast(`Saved contact "${res.contact.display_name}"`, 'success');
        setManualName('');
        setManualPhone('');
        setIsAddingManual(false);
        loadContacts(searchQuery);
      }
    } catch (err) {
      showToast(friendlyError(err, 'Failed to save contact.'), 'warning');
    } finally {
      setSavingManual(false);
    }
  };

  const handleDelete = async (id: number, name: string) => {
    try {
      await api.deleteContact(id);
      showToast(`Removed "${name}" from contacts.`, 'info');
      setContacts((prev) => prev.filter((c) => c.id !== id));
      setTotalCount((prev) => Math.max(0, prev - 1));
    } catch (err) {
      showToast(friendlyError(err, 'Could not delete contact.'), 'warning');
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = async (event) => {
      const content = event.target?.result as string;
      if (!content) return;

      try {
        const previewRes = await api.importVcf({
          vcf_content: content,
          preview: true,
        });

        if (previewRes.contacts && previewRes.contacts.length > 0) {
          setParsedVcfContacts(previewRes.contacts);
          // Default all selected
          setSelectedVcfIndices(new Set(previewRes.contacts.map((_, i) => i)));
          setVcfPreviewOpen(true);
        } else {
          showToast('No valid contacts found in this .vcf file.', 'warning');
        }
      } catch (err) {
        showToast(friendlyError(err, 'Could not parse .vcf file.'), 'warning');
      } finally {
        if (fileInputRef.current) fileInputRef.current.value = '';
      }
    };
    reader.readAsText(file);
  };

  const handleConfirmImport = async () => {
    const chosen = parsedVcfContacts.filter((_, i) => selectedVcfIndices.has(i));
    if (chosen.length === 0) {
      showToast('Select at least one contact to import.', 'warning');
      return;
    }

    setImportingVcf(true);
    try {
      const res = await api.importVcf({
        contacts: chosen,
        preview: false,
      });
      showToast(
        `Successfully imported ${res.imported_count || chosen.length} contact(s)! Total saved: ${res.total_count ?? (totalCount + (res.imported_count || chosen.length))}`,
        'success'
      );
      setVcfPreviewOpen(false);
      loadContacts(searchQuery, 1);
    } catch (err) {
      showToast(friendlyError(err, 'Import failed.'), 'warning');
    } finally {
      setImportingVcf(false);
    }
  };

  const toggleSelectAll = () => {
    if (selectedVcfIndices.size === parsedVcfContacts.length) {
      setSelectedVcfIndices(new Set());
    } else {
      setSelectedVcfIndices(new Set(parsedVcfContacts.map((_, i) => i)));
    }
  };

  return (
    <section className="rounded-2xl bg-white p-4 shadow-sm sm:p-6 border border-slate-100 transition-all space-y-4">
      <div
        role="button"
        tabIndex={0}
        onClick={() => setIsCollapsed(!isCollapsed)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            setIsCollapsed(!isCollapsed);
          }
        }}
        className={`flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 cursor-pointer select-none ${
          isCollapsed ? '' : 'border-b border-slate-100 pb-3'
        }`}
      >
        <div className="flex items-center gap-2.5">
          <Users className="w-5 h-5 text-teal-600 flex-shrink-0" />
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <h2 className="text-base font-extrabold text-slate-900">Contacts & Caller ID (.vcf)</h2>
              <span className="rounded-full bg-teal-50 border border-teal-200/80 px-2.5 py-0.5 text-[11px] font-bold text-teal-800">
                {totalCount} {totalCount === 1 ? 'contact' : 'contacts'} saved
              </span>
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              Map phone numbers to friendly names so WhatsApp reminders display who they're from.
            </p>
          </div>
        </div>

        {/* Actions Header */}
        <div className="flex items-center gap-2 self-start sm:self-auto" onClick={(e) => e.stopPropagation()}>
          <input
            type="file"
            ref={fileInputRef}
            onChange={handleFileChange}
            accept=".vcf,text/vcard"
            className="hidden"
          />
          <button
            type="button"
            onClick={() => {
              setIsCollapsed(false);
              fileInputRef.current?.click();
            }}
            className="inline-flex items-center gap-1.5 rounded-xl border border-teal-200 bg-teal-50 px-3 py-2 text-xs font-bold text-teal-800 hover:bg-teal-100 transition shadow-2xs"
          >
            <Upload className="w-3.5 h-3.5 text-teal-600" />
            <span>Import .vcf</span>
          </button>

          <button
            type="button"
            onClick={() => {
              setIsCollapsed(false);
              setIsAddingManual(!isAddingManual);
            }}
            className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3 py-2 text-xs font-bold text-white hover:bg-slate-800 transition shadow-2xs"
          >
            <UserPlus className="w-3.5 h-3.5" />
            <span>Add Contact</span>
          </button>

          <button
            type="button"
            onClick={() => setIsCollapsed(!isCollapsed)}
            aria-label={isCollapsed ? 'Expand contacts card' : 'Collapse contacts card'}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 transition ml-1"
          >
            {isCollapsed ? <ChevronDown className="w-5 h-5" /> : <ChevronUp className="w-5 h-5" />}
          </button>
        </div>
      </div>

      {!isCollapsed && (
        <div className="space-y-4 pt-1">
          {/* Manual Add Contact Form */}
          {isAddingManual && (
            <form onSubmit={handleManualSave} className="rounded-xl border border-teal-200 bg-teal-50/50 p-4 space-y-3">
              <div className="text-xs font-bold text-teal-900 flex items-center justify-between">
                <span>Add Contact Alias</span>
                <button
                  type="button"
                  onClick={() => setIsAddingManual(false)}
                  className="text-slate-400 hover:text-slate-600"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-[11px] font-bold text-slate-700 mb-1">Contact Name</label>
                  <input
                    type="text"
                    placeholder="e.g. Dr. Sarah Johnson"
                    value={manualName}
                    onChange={(e) => setManualName(e.target.value)}
                    required
                    className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs outline-none focus:border-teal-500"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-bold text-slate-700 mb-1">Phone Number</label>
                  <input
                    type="text"
                    placeholder="e.g. +234 801 234 5678"
                    value={manualPhone}
                    onChange={(e) => setManualPhone(e.target.value)}
                    required
                    className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs outline-none focus:border-teal-500"
                  />
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => setIsAddingManual(false)}
                  className="rounded-lg px-3 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-200"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={savingManual}
                  className="rounded-lg bg-teal-600 px-3.5 py-1.5 text-xs font-bold text-white hover:bg-teal-700 disabled:opacity-50 inline-flex items-center gap-1.5"
                >
                  {savingManual && <Loader2 className="w-3 h-3 animate-spin" />}
                  <span>Save Contact</span>
                </button>
              </div>
            </form>
          )}

          {/* Search contacts bar */}
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search saved contacts by name or phone..."
              className="w-full rounded-xl border border-slate-200 bg-slate-50/60 pl-9 pr-4 py-2 text-xs outline-none focus:border-teal-500 focus:bg-white"
            />
          </div>

          {/* Contacts List Table */}
          {loading ? (
            <div className="py-8 text-center text-xs text-slate-400 flex items-center justify-center gap-2">
              <Loader2 className="w-4 h-4 animate-spin text-teal-600" />
              <span>Loading contacts...</span>
            </div>
          ) : contacts.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-200 p-8 text-center">
              <Phone className="w-8 h-8 text-slate-300 mx-auto mb-2" />
              <p className="text-xs font-bold text-slate-700">No contact aliases saved yet</p>
              <p className="text-[11px] text-slate-400 mt-0.5 max-w-sm mx-auto">
                Upload your phone’s exported <code>.vcf</code> contact card to automatically identify callers in WhatsApp messages.
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto rounded-xl border border-slate-100">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50/80 text-[11px] font-bold text-slate-500 uppercase tracking-wider border-b border-slate-100">
                  <tr>
                    <th className="py-2.5 px-3">Name</th>
                    <th className="py-2.5 px-3">Phone Number</th>
                    <th className="py-2.5 px-3">Source</th>
                    <th className="py-2.5 px-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 font-medium">
                  {contacts.map((c) => (
                    <tr key={c.id} className="hover:bg-slate-50/60 transition-colors">
                      <td className="py-2.5 px-3 font-bold text-slate-900">{c.display_name}</td>
                      <td className="py-2.5 px-3 font-mono text-slate-600">{c.phone_number}</td>
                      <td className="py-2.5 px-3">
                        <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-semibold bg-slate-100 text-slate-600">
                          {c.source}
                        </span>
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        <button
                          type="button"
                          onClick={() => handleDelete(c.id, c.display_name)}
                          title="Delete contact"
                          className="p-1 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Pagination Controls */}
          {totalPages > 1 && (
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 pt-3 border-t border-slate-100 text-xs text-slate-500">
              <div>
                Showing <span className="font-bold text-slate-800">{(page - 1) * 25 + 1}</span> to{' '}
                <span className="font-bold text-slate-800">{Math.min(page * 25, totalCount)}</span> of{' '}
                <span className="font-bold text-slate-800">{totalCount}</span> contacts
              </div>
              <div className="flex items-center gap-1.5 self-end sm:self-auto">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => {
                    const prev = Math.max(1, page - 1);
                    setPage(prev);
                    loadContacts(searchQuery, prev);
                  }}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed font-medium text-slate-700 shadow-2xs transition"
                >
                  <ChevronLeft className="w-3.5 h-3.5" />
                  <span>Previous</span>
                </button>
                <span className="px-2 font-bold text-slate-700">
                  {page} / {totalPages}
                </span>
                <button
                  type="button"
                  disabled={page >= totalPages}
                  onClick={() => {
                    const next = Math.min(totalPages, page + 1);
                    setPage(next);
                    loadContacts(searchQuery, next);
                  }}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed font-medium text-slate-700 shadow-2xs transition"
                >
                  <span>Next</span>
                  <ChevronRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* VCF Preview Modal */}
      {vcfPreviewOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 backdrop-blur-xs p-4">
          <div className="w-full max-w-lg rounded-2xl bg-white shadow-2xl border border-slate-200 overflow-hidden flex flex-col max-h-[85vh]">
            <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
              <div className="flex items-center gap-2">
                <FileText className="w-5 h-5 text-teal-600" />
                <h3 className="text-sm font-bold text-slate-900">
                  Import Contacts ({parsedVcfContacts.length} found)
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setVcfPreviewOpen(false)}
                className="text-slate-400 hover:text-slate-600"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-4 bg-slate-50/70 border-b border-slate-100 flex items-center justify-between text-xs text-slate-600">
              <label className="flex items-center gap-2 cursor-pointer font-semibold">
                <input
                  type="checkbox"
                  checked={selectedVcfIndices.size === parsedVcfContacts.length && parsedVcfContacts.length > 0}
                  onChange={toggleSelectAll}
                  className="rounded text-teal-600 focus:ring-teal-500"
                />
                <span>Select All ({parsedVcfContacts.length})</span>
              </label>
              <span>{selectedVcfIndices.size} selected</span>
            </div>

            <div className="overflow-y-auto p-4 space-y-2 flex-1 divide-y divide-slate-100">
              {parsedVcfContacts.map((contact, idx) => {
                const isChecked = selectedVcfIndices.has(idx);
                return (
                  <label
                    key={idx}
                    className="flex items-center justify-between py-2 px-2 hover:bg-teal-50/50 rounded-xl cursor-pointer transition"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <input
                        type="checkbox"
                        checked={isChecked}
                        onChange={() => {
                          const next = new Set(selectedVcfIndices);
                          if (isChecked) next.delete(idx);
                          else next.add(idx);
                          setSelectedVcfIndices(next);
                        }}
                        className="rounded text-teal-600 focus:ring-teal-500"
                      />
                      <div className="min-w-0">
                        <div className="text-xs font-bold text-slate-900 truncate">{contact.name}</div>
                        <div className="text-[11px] font-mono text-slate-500">{contact.phone}</div>
                      </div>
                    </div>
                  </label>
                );
              })}
            </div>

            <div className="flex items-center justify-end gap-2 border-t border-slate-100 px-5 py-3.5 bg-slate-50/50">
              <button
                type="button"
                onClick={() => setVcfPreviewOpen(false)}
                className="rounded-xl px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-200 transition"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleConfirmImport}
                disabled={importingVcf || selectedVcfIndices.size === 0}
                className="inline-flex items-center gap-2 rounded-xl bg-teal-600 px-4 py-2 text-xs font-bold text-white shadow-xs hover:bg-teal-700 transition disabled:opacity-50"
              >
                {importingVcf && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                <span>Import {selectedVcfIndices.size} Contact{selectedVcfIndices.size === 1 ? '' : 's'}</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
};
