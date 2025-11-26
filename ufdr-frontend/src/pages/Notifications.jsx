import { useState, useEffect } from "react";
import PageSection from "../components/PageSection";
import { get, post } from "../services/apiClient";

// Mock data for development
const MOCK_NOTIFICATIONS = [
  {
    id: 1,
    title: "New Case Assigned",
    message: "You have been assigned to Case #CASE-2023-045",
    type: "alert",
    is_read: false,
    timestamp: new Date(Date.now() - 1000 * 60 * 5).toISOString(),
    action_url: "/cases/CASE-2023-045"
  },
  {
    id: 2,
    title: "Evidence Processed",
    message: "3 new evidence items have been processed for Case #CASE-2023-042",
    type: "update",
    is_read: false,
    timestamp: new Date(Date.now() - 1000 * 60 * 60 * 2).toISOString(),
    action_url: "/cases/CASE-2023-042/evidence"
  },
  {
    id: 3,
    title: "Report Generated",
    message: "Your report for Case #CASE-2023-038 is ready to download",
    type: "update",
    is_read: true,
    timestamp: new Date(Date.now() - 1000 * 60 * 60 * 24).toISOString(),
    action_url: "/reports/CASE-2023-038"
  }
];

export default function Notifications() {
  const [filter, setFilter] = useState("all");
  const [notifications, setNotifications] = useState(MOCK_NOTIFICATIONS);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const loadNotifications = async () => {
    setLoading(true);
    setError("");

    try {
      const data = await get("/notifications/");

      // If backend sends real data
      if (Array.isArray(data)) {
        setNotifications(data);
      } else if (data?.data && Array.isArray(data.data)) {
        setNotifications(data.data);
      } else {
        setNotifications(MOCK_NOTIFICATIONS);
      }
    } catch (err) {
      console.error("Notification load error:", err);
      setError("Backend unavailable. Showing demo data.");
      setNotifications(MOCK_NOTIFICATIONS);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadNotifications();
  }, []);

  const markRead = async (id) => {
    try {
      await post(`/notifications/${id}/read`);

      setNotifications((prev) =>
        prev.map((n) => (n.id === id ? { ...n, is_read: true } : n))
      );
    } catch {
      // UI fallback
      setNotifications((prev) =>
        prev.map((n) => (n.id === id ? { ...n, is_read: true } : n))
      );
    }
  };

  const markAllRead = async () => {
    try {
      await post("/notifications/mark-all-read");

      setNotifications((prev) =>
        prev.map((n) => ({ ...n, is_read: true }))
      );
    } catch {
      setNotifications((prev) =>
        prev.map((n) => ({ ...n, is_read: true }))
      );
    }
  };

  const filteredNotifications = notifications.filter((n) => {
    if (filter === "unread") return !n.is_read;
    if (filter === "alerts") return n.type === "alert";
    if (filter === "updates") return n.type === "update";
    return true;
  });

  const getTimeAgo = (dateString) => {
    const date = new Date(dateString);
    const diff = Math.floor((Date.now() - date) / 1000);

    if (diff < 60) return "Just now";
    if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
    if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
    return `${Math.floor(diff / 86400)}d ago`;
  };

  return (
    <div
      className="notifications-container"
      style={{
        padding: "1.5rem",
        backgroundColor: "#0D1B2A",
        minHeight: "100vh",
        color: "#E0E1DD"
      }}
    >
      <PageSection title="Notifications" style={{ color: "#E0E1DD" }}>
        <div style={{ marginBottom: "1.5rem" }}>
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              marginBottom: "1rem",
              flexWrap: "wrap",
              gap: "1rem"
            }}
          >
            <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
              <FilterButton active={filter === "all"} onClick={() => setFilter("all")} count={notifications.length}>All</FilterButton>
              <FilterButton active={filter === "unread"} onClick={() => setFilter("unread")} count={notifications.filter(n => !n.is_read).length}>Unread</FilterButton>
              <FilterButton active={filter === "alerts"} onClick={() => setFilter("alerts")} count={notifications.filter(n => n.type === "alert").length}>Alerts</FilterButton>
              <FilterButton active={filter === "updates"} onClick={() => setFilter("updates")} count={notifications.filter(n => n.type === "update").length}>Updates</FilterButton>
            </div>

            <button
              onClick={markAllRead}
              style={{
                padding: "0.5rem 1.25rem",
                borderRadius: "4px",
                border: "1px solid rgba(74, 144, 226, 0.3)",
                background: "rgba(27, 38, 59, 0.6)",
                color: "#E0E1DD",
                cursor: "pointer"
              }}
            >
              Mark all as read
            </button>
          </div>

          {loading && <p>Loading notifications…</p>}
          {error && <p>{error}</p>}

          {!loading && filteredNotifications.length === 0 && (
            <p style={{ textAlign: "center", opacity: 0.8 }}>
              No notifications found.
            </p>
          )}

          <div>
            {filteredNotifications.map((n) => (
              <NotificationItem
                key={n.id}
                notification={n}
                timeAgo={getTimeAgo(n.timestamp)}
                onMarkRead={markRead}
              />
            ))}
          </div>
        </div>
      </PageSection>
    </div>
  );
}

/* ---------------- Sub Components ---------------- */

const NotificationItem = ({ notification, onMarkRead, timeAgo }) => {
  const icon = notification.type === "alert" ? "⚠️" : notification.type === "update" ? "🔄" : "ℹ️";

  return (
    <div
      style={{
        display: "flex",
        padding: "1rem",
        borderBottom: "1px solid rgba(65, 90, 119, 0.2)",
        backgroundColor: notification.is_read ? "rgba(27, 38, 59, 0.3)" : "rgba(74, 144, 226, 0.1)"
      }}
    >
      <div style={{ marginRight: "1rem", fontSize: "1.25rem" }}>{icon}</div>

      <div style={{ flex: 1 }}>
        <div style={{ display: "flex", justifyContent: "space-between" }}>
          <h4 style={{ margin: 0 }}>{notification.title}</h4>
          <span style={{ fontSize: "0.8rem", opacity: 0.7 }}>{timeAgo}</span>
        </div>
        <p>{notification.message}</p>

        {!notification.is_read && (
          <button onClick={() => onMarkRead(notification.id)}>Mark as read</button>
        )}

        {notification.action_url && (
          <a href={notification.action_url} style={{ marginLeft: 10 }}>
            View details →
          </a>
        )}
      </div>
    </div>
  );
};

const FilterButton = ({ children, active, onClick, count }) => (
  <button
    onClick={onClick}
    style={{
      padding: "0.5rem 1.25rem",
      borderRadius: "4px",
      border: active ? "1px solid rgba(74,144,226,0.5)" : "1px solid rgba(65,90,119,0.3)",
      background: active ? "rgba(74,144,226,0.2)" : "rgba(27,38,59,0.4)",
      color: "#E0E1DD",
      cursor: "pointer"
    }}
  >
    {children} {count > 0 && <span>({count})</span>}
  </button>
);
