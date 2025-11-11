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
  const hasActiveFilters = filters.searchText || filters.status || filters.client || 
                          filters.property || filters.dateFrom || filters.dateTo;

  return (
    <div className="order-filters-inline">
      {/* Search Field */}
      <div className="filter-field-inline search-field">
        <Search size={16} className="field-icon" />
        <Input
          placeholder="Suchen..."
          value={filters.searchText || ''}
          onChange={(e) => handleInputChange('searchText', e.target.value)}
          onKeyPress={(e) => e.key === 'Enter' && onSearch()}
        />
      </div>

      {/* Status Filter */}
      <select
        className="filter-field-inline"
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
        className="filter-field-inline"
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
        className="filter-field-inline"
        value={filters.property || ''}
        onChange={(e) => handleInputChange('property', e.target.value)}
      >
        <option value="">Liegenschaft</option>
        {availableProperties.map((property, idx) => (
          <option key={idx} value={property}>{property}</option>
        ))}
      </select>

      {/* Date From */}
      <Input
        type="date"
        value={filters.dateFrom || ''}
        onChange={(e) => handleInputChange('dateFrom', e.target.value)}
        className="filter-field-inline date-field"
      />

      {/* Date To */}
      <Input
        type="date"
        value={filters.dateTo || ''}
        onChange={(e) => handleInputChange('dateTo', e.target.value)}
        className="filter-field-inline date-field"
      />

      {/* Action Buttons */}
      <Button onClick={onSearch} size="sm" variant="default">
        <Search size={16} />
      </Button>
      
      {hasActiveFilters && (
        <Button onClick={onReset} size="sm" variant="ghost">
          <X size={16} />
        </Button>
      )}
    </div>
  );
}
