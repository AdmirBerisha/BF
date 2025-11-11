import React from 'react';
import { Search, X, Filter } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Card, CardContent } from '@/components/ui/card';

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
    <Card className="order-filters-card">
      <CardContent className="order-filters-content">
        <div className="filter-header">
          <div className="filter-title">
            <Filter size={20} />
            <span>Filter & Suche</span>
          </div>
        </div>

        <div className="filter-grid">
          {/* Search Field */}
          <div className="filter-item filter-search">
            <Label htmlFor="search">Suche</Label>
            <div className="search-input-wrapper">
              <Search className="search-icon" size={16} />
              <Input
                id="search"
                placeholder="Referenz, Auftraggeber, Liegenschaft..."
                value={filters.searchText || ''}
                onChange={(e) => handleInputChange('searchText', e.target.value)}
                onKeyPress={(e) => e.key === 'Enter' && onSearch()}
              />
            </div>
          </div>

          {/* Status Filter */}
          <div className="filter-item">
            <Label htmlFor="status">Status</Label>
            <select
              id="status"
              className="filter-select"
              value={filters.status || ''}
              onChange={(e) => handleInputChange('status', e.target.value)}
            >
              {statusOptions.map(option => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>

          {/* Client Filter */}
          <div className="filter-item">
            <Label htmlFor="client">Auftraggeber</Label>
            <select
              id="client"
              className="filter-select"
              value={filters.client || ''}
              onChange={(e) => handleInputChange('client', e.target.value)}
            >
              <option value="">Alle</option>
              {availableClients.map((client, idx) => (
                <option key={idx} value={client}>
                  {client}
                </option>
              ))}
            </select>
          </div>

          {/* Property Filter */}
          <div className="filter-item">
            <Label htmlFor="property">Liegenschaft</Label>
            <select
              id="property"
              className="filter-select"
              value={filters.property || ''}
              onChange={(e) => handleInputChange('property', e.target.value)}
            >
              <option value="">Alle</option>
              {availableProperties.map((property, idx) => (
                <option key={idx} value={property}>
                  {property}
                </option>
              ))}
            </select>
          </div>

          {/* Date From */}
          <div className="filter-item">
            <Label htmlFor="dateFrom">Datum von</Label>
            <Input
              id="dateFrom"
              type="date"
              value={filters.dateFrom || ''}
              onChange={(e) => handleInputChange('dateFrom', e.target.value)}
            />
          </div>

          {/* Date To */}
          <div className="filter-item">
            <Label htmlFor="dateTo">Datum bis</Label>
            <Input
              id="dateTo"
              type="date"
              value={filters.dateTo || ''}
              onChange={(e) => handleInputChange('dateTo', e.target.value)}
            />
          </div>
        </div>

        {/* Action Buttons */}
        <div className="filter-actions">
          <Button onClick={onSearch} className="search-btn">
            <Search size={16} />
            Suchen
          </Button>
          {hasActiveFilters && (
            <Button onClick={onReset} variant="outline" className="reset-btn">
              <X size={16} />
              Filter zurücksetzen
            </Button>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
