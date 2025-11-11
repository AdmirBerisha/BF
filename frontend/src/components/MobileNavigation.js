import React, { useState } from 'react';
import { Menu, X, FileText, Files, Archive, UserIcon, Users as UsersIcon, FileDown, Settings, BarChart3 } from 'lucide-react';
import { Button } from '@/components/ui/button';

export function MobileNavigation({ currentUser, currentSection, setCurrentSection }) {
  const [isOpen, setIsOpen] = useState(false);

  const menuItems = [
    { id: 'orders', label: 'Aufträge', icon: FileText },
    { id: 'suppliers', label: 'Lieferanten', icon: Files },
    { id: 'products', label: 'Produkte', icon: Archive },
    { id: 'customers', label: 'Kunden', icon: UserIcon },
  ];

  // Admin-only items
  const adminItems = [
    { id: 'users', label: 'Benutzer', icon: UsersIcon },
    { id: 'audit', label: 'Audit-Log', icon: FileDown },
    { id: 'settings', label: 'Einstellungen', icon: Settings },
    { id: 'reports', label: 'Reports', icon: BarChart3 },
  ];

  const handleItemClick = (sectionId) => {
    setCurrentSection(sectionId);
    setIsOpen(false);
  };

  return (
    <div className="mobile-navigation">
      {/* Hamburger Button */}
      <Button
        variant="ghost"
        size="sm"
        onClick={() => setIsOpen(!isOpen)}
        className="mobile-nav-toggle"
      >
        {isOpen ? <X size={24} /> : <Menu size={24} />}
      </Button>

      {/* Mobile Menu Overlay */}
      {isOpen && (
        <div className="mobile-nav-overlay" onClick={() => setIsOpen(false)}>
          <div className="mobile-nav-menu" onClick={(e) => e.stopPropagation()}>
            <div className="mobile-nav-header">
              <h3>Navigation</h3>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setIsOpen(false)}
                className="mobile-nav-close"
              >
                <X size={20} />
              </Button>
            </div>
            
            <div className="mobile-nav-items">
              {menuItems.map((item) => {
                const IconComponent = item.icon;
                return (
                  <button
                    key={item.id}
                    onClick={() => handleItemClick(item.id)}
                    className={`mobile-nav-item ${currentSection === item.id ? 'active' : ''}`}
                  >
                    <IconComponent size={20} />
                    <span>{item.label}</span>
                  </button>
                );
              })}
              
              {currentUser?.role === 'admin' && (
                <>
                  <div className="mobile-nav-divider" />
                  <div className="mobile-nav-section-title">Administration</div>
                  {adminItems.map((item) => {
                    const IconComponent = item.icon;
                    return (
                      <button
                        key={item.id}
                        onClick={() => handleItemClick(item.id)}
                        className={`mobile-nav-item ${currentSection === item.id ? 'active' : ''}`}
                      >
                        <IconComponent size={20} />
                        <span>{item.label}</span>
                      </button>
                    );
                  })}
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}