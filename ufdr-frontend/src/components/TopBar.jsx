// TopBar.jsx
import { FiRefreshCw, FiDownload } from 'react-icons/fi';
import LogoutButton from './LogoutButton'; // 🎯 Import the new LogoutButton component

export default function TopBar({ title, subtitle }) {
  
  // Refresh page handler
  const handleRefresh = () => {
    window.location.reload();
  };

  // Export data handler (Placeholder logic from previous response)
  const handleExport = () => {
    // ⚠️ NOTE: This is placeholder logic. The actual data must be fetched/accessed here.
    const dataToExport = {
        timestamp: new Date().toISOString(),
        summary: { id: 10, chats: 150, calls: 50 },
        notes: ['Data notes.'],
    };
    
    const filename = `case_export_${new Date().toLocaleDateString('en-CA')}.json`;
    const jsonString = JSON.stringify(dataToExport, null, 2); 
    const blob = new Blob([jsonString], { type: 'application/json' });
    
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename; 
    
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url); 
    
    console.log(`Data exported as ${filename}`);
  };

  return (
    <header className="top-bar">
      <div className="top-bar-left">
        <h2 className="top-bar-title">{title}</h2>
        {subtitle && <p className="top-bar-subtitle">{subtitle}</p>}
      </div>
      <div className="top-bar-actions">
        
        {/* Refresh Button */}
        <button 
          onClick={handleRefresh} 
          className="top-bar-button refresh-button"
          title="Refresh page"
        >
          <FiRefreshCw className="button-icon" />
          <span>Refresh</span>
        </button>
        
        {/* Export Button */}
        <button 
          onClick={handleExport} 
          className="top-bar-button export-button"
          title="Export data"
        >
          <FiDownload className="button-icon" />
          <span>Export</span>
        </button>
        
        {/* 🎯 LOGOUT BUTTON 🎯 */}
        <LogoutButton />

      </div>

      {/* Inline styling compatible with React */}
      <style>
        {`
          .top-bar {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 24px;
            padding: 12px 0;
            color: var(--text); /* Assuming a dark theme variable */
          }

          .top-bar-left {
            flex: 1;
          }

          .top-bar-title {
            margin: 0;
            color: white; /* Adjusted for dark theme visibility */
            font-size: 1.5rem;
            font-weight: 600;
          }

          .top-bar-subtitle {
            margin: 4px 0 0;
            color: #9ca3af; /* Light gray for subtitle */
            font-size: 0.9rem;
          }

          .top-bar-actions {
            display: flex;
            gap: 12px;
          }

          .top-bar-button {
            display: flex;
            align-items: center;
            gap: 6px;
            padding: 8px 16px;
            border-radius: 6px;
            font-weight: 500;
            font-size: 0.9rem;
            cursor: pointer;
            transition: all 0.2s ease;
            border: 1px solid transparent;
          }

          .button-icon {
            font-size: 1rem;
          }
          
          /* Existing Button Styles (Adjusted for typical dark theme colors if needed) */
          
          .refresh-button {
            background-color: #374151; /* Darker background */
            color: #10b981; /* Green text */
            border-color: #4b5563;
          }

          .export-button {
            background-color: #3b82f6; /* Blue background */
            color: white;
            border-color: #2563eb;
          }

          .logout-button {
            background-color: #dc2626; /* Red for Logout */
            color: white;
            border-color: #b91c1c;
          }

          .refresh-button:hover {
            background-color: #4b5563;
            transform: translateY(-1px);
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
          }

          .export-button:hover {
            background-color: #2563eb;
            transform: translateY(-1px);
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
          }
          
          .logout-button:hover {
            background-color: #b91c1c;
            transform: translateY(-1px);
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
          }
        `}
      </style>
    </header>
  );
}