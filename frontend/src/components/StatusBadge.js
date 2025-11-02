import React from 'react';
import { Circle } from 'lucide-react';

export function StatusBadge({ status }) {
  const getStatusConfig = (status) => {
    switch (status) {
      case 'offen':
        return { label: 'Offen', color: '#dc2626', bgColor: '#fee2e2' };
      case 'terminiert':
        return { label: 'Terminiert', color: '#ea580c', bgColor: '#ffedd5' };
      case 'in_bearbeitung':
        return { label: 'In Bearbeitung', color: '#ca8a04', bgColor: '#fef3c7' };
      case 'erledigt':
        return { label: 'Erledigt', color: '#16a34a', bgColor: '#dcfce7' };
      default:
        return { label: 'Offen', color: '#dc2626', bgColor: '#fee2e2' };
    }
  };

  const config = getStatusConfig(status);

  return (
    <div 
      className="status-badge" 
      style={{ 
        backgroundColor: config.bgColor,
        color: config.color,
      }}
      data-testid={`status-${status}`}
    >
      <Circle size={8} fill={config.color} color={config.color} />
      <span>{config.label}</span>
    </div>
  );
}
