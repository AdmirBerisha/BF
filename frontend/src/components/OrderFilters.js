import React from 'react';
import { Search, X, Filter } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';

export function OrderFilters({ 
  filters, 
  onFiltersChange, 
  onSearch, 
  onReset,
  currentView,
  availableClients = [],
  availableProperties = []
}) {
  const handleInputChange = (field, value) => {
    onFiltersChange({ ...filters, [field]: value });
  };

  // Get available statuses based on current view
  const getStatusOptions = () => {
    switch (currentView) {
      case 'active':
        return [
          { value: '', label: 'Alle' },
          { value: 'offen', label: 'Offen' },
          { value: 'terminiert', label: 'Terminiert' },
          { value: 'in_bearbeitung', label: 'In Bearbeitung' }
        ];
      case 'billing':
        return [
          { value: '', label: 'Alle' },
          { value: 'erledigt', label: 'Erledigt' }
        ];
      case 'invoiced':
        return [
          { value: '', label: 'Alle' },
          { value: 'verrechnet', label: 'Verrechnet' }
        ];
      case 'archived':
        return [
          { value: '', label: 'Alle' },
          { value: 'archiv', label: 'Archiv' }
        ];
      default:
        return [{ value: '', label: 'Alle' }];
    }
  };

  const statusOptions = getStatusOptions();
  const hasActiveFilters = filters.searchText || filters.status || filters.client || 
                          filters.property || filters.dateFrom || filters.dateTo;

  return (
    <div className="order-filters-compact">
      <div className="filter-row">
        {/* Search Field */}
        <div className="filter-search-compact">
          <Search className="search-icon-compact" size={16} />
          <Input
            placeholder="Suche: Referenz, Auftraggeber, Liegenschaft..."
            value={filters.searchText || ''}
            onChange={(e) => handleInputChange('searchText', e.target.value)}
            onKeyPress={(e) => e.key === 'Enter' && onSearch()}
            className="search-input-compact"
          />
        </div>

        {/* Status Filter */}
        <select
          className="filter-select-compact"
          value={filters.status || ''}
          onChange={(e) => handleInputChange('status', e.target.value)}
        >
          {statusOptions.map(option => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>

        {/* Client Filter */}
        <select
          className="filter-select-compact"
          value={filters.client || ''}
          onChange={(e) => handleInputChange('client', e.target.value)}
        >
          <option value="">Alle Auftraggeber</option>
          {availableClients.map((client, idx) => (
            <option key={idx} value={client}>
              {client}
            </option>
          ))}
        </select>

        {/* Property Filter */}
        <select
          className="filter-select-compact"
          value={filters.property || ''}
          onChange={(e) => handleInputChange('property', e.target.value)}
        >
          <option value="">Alle Liegenschaften</option>
          {availableProperties.map((property, idx) => (
            <option key={idx} value={property}>
              {property}
            </option>
          ))}
        </select>

        {/* Date From */}
        <Input
          type="date"
          value={filters.dateFrom || ''}
          onChange={(e) => handleInputChange('dateFrom', e.target.value)}
          className="date-input-compact"
          placeholder="Von"
        />

        {/* Date To */}
        <Input
          type="date"
          value={filters.dateTo || ''}
          onChange={(e) => handleInputChange('dateTo', e.target.value)}
          className="date-input-compact"
          placeholder="Bis"
        />

        {/* Action Buttons */}
        <Button onClick={onSearch} size="sm" className="filter-btn-compact">
          <Search size={14} />
          Suchen
        </Button>
        
        {hasActiveFilters && (
          <Button onClick={onReset} variant="ghost" size="sm" className="filter-btn-compact">
            <X size={14} />
          </Button>
        )}
      </div>
    </div>
  );
}
