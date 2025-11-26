export default function PageSection({ title, children, className = '' }) {
  return (
    <section
      className={`page-section ${className}`}
      style={{
        background: "var(--surface)",
        padding: 20,
        borderRadius: 16,
        boxShadow: "0 10px 25px rgba(15,23,42,0.05)",
        color: "var(--text-primary)"
      }}
    >
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          marginBottom: 12
        }}
      >
        <h3 style={{ margin: 0 }}>{title}</h3>
      </div>
      {children}
    </section>
  );
}

