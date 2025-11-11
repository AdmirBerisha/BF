import React, { useState } from 'react';
import { Filter, X, Search } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog';

export function MobileFilters({ 
  filters, 
  onFiltersChange, 
  onSearch, 
  onReset,
  currentView,
  availableClients = [],
  availableProperties = [],
  totalCount = 0
}) {
  const [isOpen, setIsOpen] = useState(false);

  const handleInputChange = (field, value) => {
    const newFilters = { ...filters, [field]: value };
    onFiltersChange(newFilters);
    // Auto-apply filters on change
    setTimeout(() => onSearch(), 100);
  };

  const handleReset = () => {
    onReset();
    setIsOpen(false);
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
    <div className="mobile-filters">
      <div className="mobile-filters-bar">
        <Dialog open={isOpen} onOpenChange={setIsOpen}>
          <DialogTrigger asChild>
            <Button variant="outline" size="sm" className="mobile-filter-toggle">
              <Filter size={16} />
              Filter
              {hasActiveFilters && <div className="filter-indicator" />}
            </Button>
          </DialogTrigger>
          <DialogContent className="mobile-filter-modal">
            <DialogHeader>
              <DialogTitle>Aufträge filtern</DialogTitle>
            </DialogHeader>
            
            <div className="mobile-filter-form">
              {/* Search Field */}
              <div className="mobile-filter-group">
                <Label htmlFor="mobile-search">Suche</Label>
                <div className="mobile-search-input">
                  <Search size={16} className="search-icon" />
                  <Input
                    id="mobile-search"
                    placeholder="Referenz, Auftraggeber, Liegenschaft..."
                    value={filters.searchText || ''}
                    onChange={(e) => handleInputChange('searchText', e.target.value)}
                  />
                </div>
              </div>

              {/* Status Filter */}
              <div className="mobile-filter-group">
                <Label htmlFor="mobile-status">Status</Label>
                <select
                  id="mobile-status"
                  className="mobile-filter-select"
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
              <div className="mobile-filter-group">
                <Label htmlFor="mobile-client">Auftraggeber</Label>
                <select
                  id="mobile-client"
                  className="mobile-filter-select"
                  value={filters.client || ''}
                  onChange={(e) => handleInputChange('client', e.target.value)}
                >
                  <option value="">Alle</option>
                  {availableClients.map((client, idx) => (
                    <option key={idx} value={client}>{client}</option>
                  ))}
                </select>
              </div>

              {/* Property Filter */}
              <div className="mobile-filter-group">
                <Label htmlFor="mobile-property">Liegenschaft</Label>
                <select
                  id="mobile-property"
                  className="mobile-filter-select"
                  value={filters.property || ''}
                  onChange={(e) => handleInputChange('property', e.target.value)}
                >
                  <option value="">Alle</option>
                  {availableProperties.map((property, idx) => (
                    <option key={idx} value={property}>{property}</option>
                  ))}
                </select>
              </div>

              {/* Date Range */}
              <div className="mobile-filter-group mobile-date-group">
                <Label>Datum-Bereich</Label>
                <div className="mobile-date-inputs">
                  <div className="mobile-date-field">
                    <Label htmlFor="mobile-date-from">Von</Label>
                    <Input
                      id="mobile-date-from"
                      type="date"
                      value={filters.dateFrom || ''}
                      onChange={(e) => handleInputChange('dateFrom', e.target.value)}
                    />
                  </div>
                  <div className="mobile-date-field">
                    <Label htmlFor="mobile-date-to">Bis</Label>
                    <Input
                      id="mobile-date-to"
                      type="date"
                      value={filters.dateTo || ''}
                      onChange={(e) => handleInputChange('dateTo', e.target.value)}
                    />
                  </div>
                </div>
              </div>

              {/* Actions */}
              <div className="mobile-filter-actions">
                {hasActiveFilters && (
                  <Button onClick={handleReset} variant="ghost" className="mobile-filter-btn">
                    <X size={16} />
                    Zurücksetzen
                  </Button>
                )}
                <Button onClick={() => setIsOpen(false)} className="mobile-filter-btn">
                  Filter anwenden
                </Button>
              </div>
            </div>
          </DialogContent>
        </Dialog>

        <div className="mobile-results-count">
          {totalCount} Treffer
        </div>
      </div>
    </div>
  );
}