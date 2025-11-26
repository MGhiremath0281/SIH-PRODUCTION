// LogoutButton.jsx
import React from 'react';
import { FiLogOut } from 'react-icons/fi'; // Icon for logout

/**
 * Handles the user logout process.
 */
const handleLogout = () => {
    try {
        // 1. 🗑️ Clear the JWT token. 
        // We use "jwtToken" to match the key fixed in apiClient.js and Login.jsx.
        localStorage.removeItem("jwtToken");

        // 2. 🌐 Redirect the user to the login page.
        window.location.href = "/login";
        
    } catch (error) {
        console.error("Error during logout:", error);
        // Fallback redirection
        window.location.href = "/login"; 
    }
};

/**
 * A styled button component for logging out.
 * This is designed to fit seamlessly into the TopBar's action area.
 */
export default function LogoutButton() {
  return (
    <button 
      onClick={handleLogout} 
      className="top-bar-button logout-button"
      title="Log out"
    >
      <FiLogOut className="button-icon" />
      <span>Logout</span>
    </button>
  );
}