import React from 'react';
import { Search, X } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';

export function OrderFilters({ 
  filters, 
  onFiltersChange, 
  onSearch, 
  onReset,
  currentView,
  availableClients = [],
  availableProperties = [],
  totalCount = 0
}) {
  const handleInputChange = (field, value) => {
    const newFilters = { ...filters, [field]: value };
    onFiltersChange(newFilters);
    // Auto-apply filters on change
    setTimeout(() => onSearch(), 100);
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
        return [{ value: '', label: 'Alle' }, { value: 'erledigt', label: 'Erledigt' }];
      case 'invoiced':
        return [{ value: '', label: 'Alle' }, { value: 'verrechnet', label: 'Verrechnet' }];
      case 'archived':
        return [{ value: '', label: 'Alle' }, { value: 'archiv', label: 'Archiv' }];
      default:
        return [{ value: '', label: 'Alle' }];
    }
  };

  const statusOptions = getStatusOptions();

  return (
    <div className="order-filters-bar">
      {/* Search Input */}
      <input
        type="text"
        className="filter-dropdown search-dropdown"
        placeholder="Suchen..."
        value={filters.searchText || ''}
        onChange={(e) => handleInputChange('searchText', e.target.value)}
        onKeyPress={(e) => {
          if (e.key === 'Enter') {
            onSearch();
          }
        }}
      />

      {/* Search Button */}
      <Button
        size="sm"
        onClick={onSearch}
        className="search-button-compact"
        title="Suchen"
      >
        <Search size={16} />
      </Button>

      {/* Status Filter */}
      <select
        className="filter-dropdown"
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
        className="filter-dropdown"
        value={filters.client || ''}
        onChange={(e) => handleInputChange('client', e.target.value)}
      >
        <option value="">Auftraggeber</option>
        {availableClients.map((client, idx) => (
          <option key={idx} value={client}>{client}</option>
        ))}
      </select>

      {/* Property Filter */}
      <select
        className="filter-dropdown"
        value={filters.property || ''}
        onChange={(e) => handleInputChange('property', e.target.value)}
      >
        <option value="">Liegenschaft</option>
        {availableProperties.map((property, idx) => (
          <option key={idx} value={property}>{property}</option>
        ))}
      </select>

      {/* Date From */}
      <input
        type="date"
        value={filters.dateFrom || ''}
        onChange={(e) => handleInputChange('dateFrom', e.target.value)}
        className="filter-dropdown date-filter"
        placeholder="Von"
      />

      {/* Date To */}
      <input
        type="date"
        value={filters.dateTo || ''}
        onChange={(e) => handleInputChange('dateTo', e.target.value)}
        className="filter-dropdown date-filter"
        placeholder="Bis"
      />

      {/* Results Count */}
      <div className="filter-results-count">
        {totalCount} Treffer
      </div>
    </div>
  );
}
