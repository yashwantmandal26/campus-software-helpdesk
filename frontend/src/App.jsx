import { useCallback, useEffect, useState } from "react";
import {
  Plus,
  Search,
  RefreshCw,
  AlertCircle,
  Inbox,
  Terminal,
  X,
  CheckCircle2,
} from "lucide-react";
import { getHealth, getMeta, getTicket, listTickets } from "./api";
import { FALLBACK_META, formatShortDate, statusSlug } from "./utils";
import { PriorityLabel, StatusBadge } from "./components/StatusBadge";
import { NewTicketModal } from "./components/NewTicketModal";
import { TicketDetailView } from "./components/TicketDetailView";

export default function App() {
  const [meta, setMeta] = useState(FALLBACK_META);
  const [health, setHealth] = useState(null);

  const [tickets, setTickets] = useState([]);
  const [counts, setCounts] = useState({ total: 0, open: 0, in_progress: 0, resolved: 0 });
  const [loadingList, setLoadingList] = useState(true);
  const [listError, setListError] = useState("");

  const [filters, setFilters] = useState({
    status: "",
    category: "",
    priority: "",
    search: "",
  });
  const [searchDraft, setSearchDraft] = useState("");

  const [selectedTicket, setSelectedTicket] = useState(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [detailError, setDetailError] = useState("");

  const [isNewModalOpen, setIsNewModalOpen] = useState(false);
  const [toast, setToast] = useState("");

  const showToast = useCallback((message) => {
    setToast(message);
  }, []);

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(""), 3200);
    return () => window.clearTimeout(timer);
  }, [toast]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setFilters((prev) =>
        prev.search === searchDraft ? prev : { ...prev, search: searchDraft }
      );
    }, 220);
    return () => window.clearTimeout(timer);
  }, [searchDraft]);

  const loadSystemInfo = useCallback(async () => {
    try {
      const [metaData, healthData] = await Promise.all([getMeta(), getHealth()]);
      setMeta(metaData);
      setHealth(healthData);
    } catch {
      setHealth({
        status: "degraded",
        frappe_reachable: false,
        message: "FastAPI backend is unreachable on port 8001.",
      });
    }
  }, []);

  const fetchTickets = useCallback(async () => {
    setLoadingList(true);
    setListError("");
    try {
      const data = await listTickets(filters);
      setTickets(data.tickets || []);
      setCounts(data.counts || { total: 0, open: 0, in_progress: 0, resolved: 0 });
    } catch (err) {
      setListError(err.message || "Failed to load tickets.");
    } finally {
      setLoadingList(false);
    }
  }, [filters]);

  useEffect(() => {
    loadSystemInfo();
  }, [loadSystemInfo]);

  useEffect(() => {
    fetchTickets();
  }, [fetchTickets]);

  const openTicket = async (ticketId) => {
    setLoadingDetail(true);
    setDetailError("");
    try {
      const detail = await getTicket(ticketId);
      setSelectedTicket(detail);
    } catch (err) {
      setDetailError(err.message || "Could not load ticket details.");
    } finally {
      setLoadingDetail(false);
    }
  };

  const handleTicketCreated = (created) => {
    setIsNewModalOpen(false);
    setSelectedTicket(created);
    showToast(`Ticket #${created.id} created.`);
    fetchTickets();
  };

  const handleTicketUpdated = (updated) => {
    setSelectedTicket(updated);
    fetchTickets();
  };

  const clearFilters = () => {
    setSearchDraft("");
    setFilters({ status: "", category: "", priority: "", search: "" });
  };

  const hasActiveFilters = Boolean(
    filters.status || filters.category || filters.priority || filters.search
  );

  const summaryTabs = [
    { label: "All", value: "", count: counts.total, slug: "all" },
    { label: "Open", value: "Open", count: counts.open, slug: "open" },
    { label: "In Progress", value: "In Progress", count: counts.in_progress, slug: "in-progress" },
    { label: "Resolved", value: "Resolved", count: counts.resolved, slug: "resolved" },
  ];

  const systemOk = health?.status === "ok";

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-inner">
          <button
            type="button"
            className="brand"
            onClick={() => {
              setSelectedTicket(null);
              setDetailError("");
            }}
          >
            <span className="brand-mark" aria-hidden="true">
              <Terminal size={16} />
            </span>
            <span className="brand-text">
              <span className="brand-title">Campus Software Helpdesk</span>
              <span className="brand-subtitle">IT Support · Issue Tracker</span>
            </span>
          </button>

          <div className="topbar-right">
            {health && (
              <span
                className={`health-pill ${systemOk ? "health-ok" : "health-warn"}`}
                title={health.message}
              >
                <span className="health-dot" aria-hidden="true" />
                {systemOk ? "Frappe connected" : "Backend notice"}
              </span>
            )}
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => setIsNewModalOpen(true)}
            >
              <Plus size={16} />
              New Ticket
            </button>
          </div>
        </div>
      </header>

      <main className="main-container">
        {health && !systemOk && (
          <div className="notice-banner" role="status">
            <AlertCircle size={16} />
            <span>{health.message}</span>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => {
                loadSystemInfo();
                fetchTickets();
              }}
            >
              Retry
            </button>
          </div>
        )}

        {detailError && (
          <div className="alert-error detail-banner" role="alert">
            <AlertCircle size={16} />
            <span>{detailError}</span>
            <button
              type="button"
              className="icon-btn"
              onClick={() => setDetailError("")}
              aria-label="Dismiss error"
            >
              <X size={15} />
            </button>
          </div>
        )}

        {loadingDetail && (
          <div className="panel loading-panel">
            <RefreshCw size={16} className="spin" />
            <span>Loading ticket details...</span>
          </div>
        )}

        {!loadingDetail && selectedTicket ? (
          <TicketDetailView
            ticket={selectedTicket}
            meta={meta}
            onBack={() => setSelectedTicket(null)}
            onUpdated={handleTicketUpdated}
            onNotify={showToast}
          />
        ) : !loadingDetail ? (
          <section className="dashboard">
            <div className="dashboard-header">
              <div>
                <h1>Software Tickets</h1>
                <p className="muted-sm">
                  Report and track campus software, license, VPN, and lab PC issues.
                </p>
              </div>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => {
                  loadSystemInfo();
                  fetchTickets();
                }}
                disabled={loadingList}
                aria-label="Refresh tickets"
              >
                <RefreshCw size={14} className={loadingList ? "spin" : ""} />
                Refresh
              </button>
            </div>

            <div className="filter-tabs" role="tablist" aria-label="Filter by status">
              {summaryTabs.map((tab) => {
                const active = filters.status === tab.value;
                return (
                  <button
                    key={tab.label}
                    type="button"
                    role="tab"
                    aria-selected={active}
                    className={`filter-tab ${active ? `filter-tab-active filter-tab-active-${tab.slug}` : ""}`}
                    onClick={() => setFilters((prev) => ({ ...prev, status: tab.value }))}
                  >
                    {tab.slug !== "all" && (
                      <span className={`status-dot dot-${tab.slug}`} aria-hidden="true" />
                    )}
                    <span>{tab.label}</span>
                    <span className="count-pill">{tab.count}</span>
                  </button>
                );
              })}
            </div>

            <div className="panel list-panel">
              <div className="toolbar">
                <div className="search-wrap">
                  <Search size={15} className="search-icon" aria-hidden="true" />
                  <input
                    type="search"
                    placeholder="Search ID, subject, reporter email..."
                    value={searchDraft}
                    onChange={(e) => setSearchDraft(e.target.value)}
                    aria-label="Search tickets"
                  />
                </div>

                <div className="toolbar-selects">
                  <select
                    value={filters.category}
                    onChange={(e) => setFilters((prev) => ({ ...prev, category: e.target.value }))}
                    aria-label="Filter by category"
                  >
                    <option value="">All categories</option>
                    {meta.categories.map((cat) => (
                      <option key={cat} value={cat}>
                        {cat}
                      </option>
                    ))}
                  </select>

                  <select
                    value={filters.priority}
                    onChange={(e) => setFilters((prev) => ({ ...prev, priority: e.target.value }))}
                    aria-label="Filter by priority"
                  >
                    <option value="">All priorities</option>
                    {meta.priorities.map((prio) => (
                      <option key={prio} value={prio}>
                        {prio}
                      </option>
                    ))}
                  </select>

                  {hasActiveFilters && (
                    <button type="button" className="btn btn-ghost btn-sm" onClick={clearFilters}>
                      Clear
                    </button>
                  )}
                </div>
              </div>

              {listError ? (
                <div className="empty-state">
                  <AlertCircle size={22} className="empty-icon-error" />
                  <h3>Could not load tickets</h3>
                  <p>{listError}</p>
                  <button type="button" className="btn btn-secondary" onClick={fetchTickets}>
                    Try again
                  </button>
                </div>
              ) : loadingList ? (
                <div className="skeleton-list" aria-busy="true" aria-label="Loading tickets">
                  {[0, 1, 2, 3].map((row) => (
                    <div key={row} className="skeleton-row">
                      <span className="skeleton sk-id" />
                      <span className="skeleton sk-subject" />
                      <span className="skeleton sk-email" />
                      <span className="skeleton sk-badge" />
                    </div>
                  ))}
                </div>
              ) : tickets.length === 0 ? (
                <div className="empty-state">
                  <Inbox size={22} className="empty-icon" />
                  <h3>{hasActiveFilters ? "No matching tickets" : "No tickets yet"}</h3>
                  <p>
                    {hasActiveFilters
                      ? "Adjust your search or filters to see other tickets."
                      : "Create the first campus software issue ticket to get started."}
                  </p>
                  {hasActiveFilters ? (
                    <button type="button" className="btn btn-secondary" onClick={clearFilters}>
                      Clear filters
                    </button>
                  ) : (
                    <button
                      type="button"
                      className="btn btn-primary"
                      onClick={() => setIsNewModalOpen(true)}
                    >
                      <Plus size={15} />
                      New Ticket
                    </button>
                  )}
                </div>
              ) : (
                <>
                  <div className="table-wrap desktop-only">
                    <table className="ticket-table">
                      <thead>
                        <tr>
                          <th className="col-id">ID</th>
                          <th className="col-issue">Issue</th>
                          <th className="col-reporter">Reporter</th>
                          <th className="col-priority">Priority</th>
                          <th className="col-status">Status</th>
                          <th className="col-updated">Updated</th>
                        </tr>
                      </thead>
                      <tbody>
                        {tickets.map((ticket) => (
                          <tr
                            key={ticket.id}
                            tabIndex={0}
                            onClick={() => openTicket(ticket.id)}
                            onKeyDown={(e) => {
                              if (e.key === "Enter" || e.key === " ") {
                                e.preventDefault();
                                openTicket(ticket.id);
                              }
                            }}
                          >
                            <td className="mono muted-id">#{ticket.id}</td>
                            <td>
                              <div className="cell-subject">{ticket.subject}</div>
                              <div className="cell-meta">{ticket.category}</div>
                            </td>
                            <td className="cell-reporter">{ticket.reporter_email}</td>
                            <td>
                              <PriorityLabel priority={ticket.priority} />
                            </td>
                            <td>
                              <StatusBadge status={ticket.status} />
                            </td>
                            <td className="cell-date">{formatShortDate(ticket.updated_at)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>

                  <div className="mobile-cards mobile-only">
                    {tickets.map((ticket) => (
                      <button
                        key={ticket.id}
                        type="button"
                        className={`mobile-card border-left-${statusSlug(ticket.status)}`}
                        onClick={() => openTicket(ticket.id)}
                      >
                        <div className="mobile-card-top">
                          <span className="mono muted-id">#{ticket.id}</span>
                          <StatusBadge status={ticket.status} />
                        </div>
                        <div className="mobile-card-subject">{ticket.subject}</div>
                        <div className="mobile-card-meta">
                          <span>{ticket.category}</span>
                          <PriorityLabel priority={ticket.priority} />
                        </div>
                        <div className="mobile-card-bottom">
                          <span className="truncate">{ticket.reporter_email}</span>
                          <span className="nowrap">{formatShortDate(ticket.updated_at)}</span>
                        </div>
                      </button>
                    ))}
                  </div>
                </>
              )}
            </div>
          </section>
        ) : null}
      </main>

      <NewTicketModal
        isOpen={isNewModalOpen}
        meta={meta}
        onClose={() => setIsNewModalOpen(false)}
        onCreated={handleTicketCreated}
      />

      {toast && (
        <div className="toast" role="status">
          <CheckCircle2 size={15} />
          <span>{toast}</span>
        </div>
      )}
    </div>
  );
}
