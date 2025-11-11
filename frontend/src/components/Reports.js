import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { BarChart3, Download, Calendar, Filter, TrendingUp, FileSpreadsheet, FileText } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { toast } from 'sonner';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

export function Reports() {
  const [ordersSummary, setOrdersSummary] = useState(null);
  const [monthlyBreakdown, setMonthlyBreakdown] = useState(null);
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState(false);
  const [filters, setFilters] = useState({
    start_date: '',
    end_date: '',
    status: '',
    year: new Date().getFullYear()
  });
  const [exportFilters, setExportFilters] = useState({
    status_group: '',
    date_from: '',
    date_to: '',
    client: ''
  });

  useEffect(() => {
    fetchReports();
  }, []);

  const fetchReports = async () => {
    try {
      setLoading(true);
      const token = localStorage.getItem('token');
      const headers = { Authorization: `Bearer ${token}` };

      // Build query params for orders summary
      const params = new URLSearchParams();
      if (filters.start_date) params.append('start_date', filters.start_date);
      if (filters.end_date) params.append('end_date', filters.end_date);
      if (filters.status) params.append('status', filters.status);

      // Fetch reports
      const [summaryRes, monthlyRes] = await Promise.all([
        axios.get(`${API}/reports/orders-summary?${params.toString()}`, { headers }),
        axios.get(`${API}/reports/monthly-breakdown?year=${filters.year}`, { headers })
      ]);

      setOrdersSummary(summaryRes.data);
      setMonthlyBreakdown(monthlyRes.data);
    } catch (error) {
      console.error('Error fetching reports:', error);
      toast.error('Fehler beim Laden der Reports');
    } finally {
      setLoading(false);
    }
  };

  const handleExportCSV = async () => {
    try {
      setExporting(true);
      const token = localStorage.getItem('token');
      
      // Build query params
      const params = new URLSearchParams();
      if (exportFilters.status_group) params.append('status_group', exportFilters.status_group);
      if (exportFilters.date_from) params.append('date_from', exportFilters.date_from);
      if (exportFilters.date_to) params.append('date_to', exportFilters.date_to);
      if (exportFilters.client) params.append('client', exportFilters.client);
      
      const response = await axios.get(`${API}/reports/export/csv?${params.toString()}`, {
        headers: { Authorization: `Bearer ${token}` },
        responseType: 'blob'
      });

      // Create download link
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      const filename = response.headers['content-disposition']?.split('filename=')[1] || 
                       `auftrage_export_${new Date().toISOString().split('T')[0]}.csv`;
      link.setAttribute('download', filename.replace(/"/g, ''));
      document.body.appendChild(link);
      link.click();
      link.remove();

      toast.success('CSV-Export erfolgreich heruntergeladen');
    } catch (error) {
      console.error('Error exporting CSV:', error);
      toast.error(error.response?.data?.detail || 'Fehler beim Exportieren');
    } finally {
      setExporting(false);
    }
  };

  const handleExportExcel = async () => {
    try {
      setExporting(true);
      const token = localStorage.getItem('token');
      
      // Build query params
      const params = new URLSearchParams();
      if (exportFilters.status_group) params.append('status_group', exportFilters.status_group);
      if (exportFilters.date_from) params.append('date_from', exportFilters.date_from);
      if (exportFilters.date_to) params.append('date_to', exportFilters.date_to);
      if (exportFilters.client) params.append('client', exportFilters.client);
      
      const response = await axios.get(`${API}/reports/export/excel?${params.toString()}`, {
        headers: { Authorization: `Bearer ${token}` },
        responseType: 'blob'
      });

      // Create download link
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      const filename = response.headers['content-disposition']?.split('filename=')[1] || 
                       `auftrage_export_${new Date().toISOString().split('T')[0]}.xlsx`;
      link.setAttribute('download', filename.replace(/"/g, ''));
      document.body.appendChild(link);
      link.click();
      link.remove();

      toast.success('Excel-Export erfolgreich heruntergeladen');
    } catch (error) {
      console.error('Error exporting Excel:', error);
      toast.error(error.response?.data?.detail || 'Fehler beim Exportieren');
    } finally {
      setExporting(false);
    }
  };

  const formatCurrency = (amount) => {
    return new Intl.NumberFormat('de-CH', {
      style: 'currency',
      currency: 'CHF'
    }).format(amount);
  };

  if (loading) {
    return (
      <div className="reports loading">
        <p>Laden...</p>
      </div>
    );
  }

  return (
    <div className="reports">
      <div className="section-header">
        <div className="section-title">
          <BarChart3 size={24} />
          <h2>Reports & Statistiken</h2>
        </div>
        <Button onClick={handleExportCSV}>
          <Download size={20} />
          CSV Export
        </Button>
      </div>

      {/* Filters */}
      <Card className="filters-card">
        <CardHeader>
          <CardTitle>
            <Filter size={20} />
            Filter
          </CardTitle>
          <CardDescription>Filtern Sie die Reports nach Zeitraum und Status</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="filters-form">
            <div className="form-row">
              <div className="form-group">
                <Label htmlFor="start_date">Von Datum</Label>
                <Input
                  id="start_date"
                  type="date"
                  value={filters.start_date}
                  onChange={(e) => setFilters({ ...filters, start_date: e.target.value })}
                />
              </div>
              <div className="form-group">
                <Label htmlFor="end_date">Bis Datum</Label>
                <Input
                  id="end_date"
                  type="date"
                  value={filters.end_date}
                  onChange={(e) => setFilters({ ...filters, end_date: e.target.value })}
                />
              </div>
              <div className="form-group">
                <Label htmlFor="status">Status</Label>
                <select
                  id="status"
                  value={filters.status}
                  onChange={(e) => setFilters({ ...filters, status: e.target.value })}
                  className="form-select"
                >
                  <option value="">Alle Status</option>
                  <option value="offen">Offen</option>
                  <option value="terminiert">Terminiert</option>
                  <option value="in_bearbeitung">In Bearbeitung</option>
                  <option value="erledigt">Erledigt</option>
                  <option value="verrechnet">Verrechnet</option>
                  <option value="archiv">Archiv</option>
                </select>
              </div>
              <div className="form-group">
                <Label htmlFor="year">Jahr</Label>
                <Input
                  id="year"
                  type="number"
                  value={filters.year}
                  onChange={(e) => setFilters({ ...filters, year: parseInt(e.target.value) })}
                  min="2020"
                  max="2030"
                />
              </div>
            </div>
            <div className="filter-actions">
              <Button onClick={fetchReports}>
                Reports aktualisieren
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Export Section */}
      <Card className="export-card">
        <CardHeader>
          <CardTitle>
            <Download size={20} />
            Aufträge Export
          </CardTitle>
          <CardDescription>
            Exportieren Sie alle Aufträge mit vollständigen Rapport- und Materialdaten
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="export-form">
            <div className="form-row">
              <div className="form-group">
                <Label htmlFor="export_status_group">Status-Kategorie</Label>
                <select
                  id="export_status_group"
                  value={exportFilters.status_group}
                  onChange={(e) => setExportFilters({ ...exportFilters, status_group: e.target.value })}
                  className="form-select"
                >
                  <option value="">Alle</option>
                  <option value="active">Aktiv (Offen, Terminiert, In Bearbeitung)</option>
                  <option value="billing">Abrechnen (Erledigt)</option>
                  <option value="invoiced">Verrechnet</option>
                  <option value="archived">Archiv</option>
                </select>
              </div>
              <div className="form-group">
                <Label htmlFor="export_date_from">Von Datum</Label>
                <Input
                  id="export_date_from"
                  type="date"
                  value={exportFilters.date_from}
                  onChange={(e) => setExportFilters({ ...exportFilters, date_from: e.target.value })}
                />
              </div>
              <div className="form-group">
                <Label htmlFor="export_date_to">Bis Datum</Label>
                <Input
                  id="export_date_to"
                  type="date"
                  value={exportFilters.date_to}
                  onChange={(e) => setExportFilters({ ...exportFilters, date_to: e.target.value })}
                />
              </div>
              <div className="form-group">
                <Label htmlFor="export_client">Auftraggeber (optional)</Label>
                <Input
                  id="export_client"
                  placeholder="Auftraggeber suchen..."
                  value={exportFilters.client}
                  onChange={(e) => setExportFilters({ ...exportFilters, client: e.target.value })}
                />
              </div>
            </div>
            <div className="export-actions">
              <Button 
                onClick={handleExportCSV} 
                disabled={exporting}
                className="export-btn"
              >
                <FileText size={16} />
                {exporting ? 'Exportiere...' : 'Als CSV exportieren'}
              </Button>
              <Button 
                onClick={handleExportExcel} 
                disabled={exporting}
                variant="outline"
                className="export-btn"
              >
                <FileSpreadsheet size={16} />
                {exporting ? 'Exportiere...' : 'Als Excel exportieren'}
              </Button>
            </div>
            <div className="export-info">
              <p className="info-text">
                <strong>Export enthält:</strong> Referenz, Datum, Auftraggeber, Liegenschaft, Ort, Status, 
                Status-Kategorie, Ansprechperson, Beschreibung, Rapporte (Anzahl, Stunden, Kosten), 
                Materialien (Anzahl, Gesamtkosten), Interne Notizen
              </p>
              <p className="info-text">
                <strong>Sortierung:</strong> Datum (neueste zuerst)
              </p>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Orders Summary */}
      {ordersSummary && (
        <div className="report-section">
          <h3>Auftrags-Übersicht</h3>
          <div className="summary-grid">
            <Card className="summary-card">
              <CardHeader>
                <CardTitle>Gesamt Aufträge</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="summary-value">{ordersSummary.total_orders}</div>
              </CardContent>
            </Card>

            <Card className="summary-card">
              <CardHeader>
                <CardTitle>Gesamtstunden</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="summary-value">{ordersSummary.total_hours.toFixed(2)}</div>
                <div className="summary-unit">Stunden</div>
              </CardContent>
            </Card>

            <Card className="summary-card">
              <CardHeader>
                <CardTitle>Gesamtumsatz</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="summary-value">{formatCurrency(ordersSummary.total_revenue)}</div>
              </CardContent>
            </Card>

            <Card className="summary-card">
              <CardHeader>
                <CardTitle>Materialkosten</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="summary-value">{formatCurrency(ordersSummary.total_material_cost)}</div>
              </CardContent>
            </Card>
          </div>

          {/* Status Breakdown */}
          <Card className="breakdown-card">
            <CardHeader>
              <CardTitle>Aufträge nach Status</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="status-breakdown">
                {Object.entries(ordersSummary.by_status).map(([status, count]) => (
                  <div key={status} className="status-item">
                    <div className="status-bar-container">
                      <div className="status-label">{status}</div>
                      <div className="status-bar-wrapper">
                        <div
                          className="status-bar"
                          style={{ width: `${(count / ordersSummary.total_orders) * 100}%` }}
                        />
                      </div>
                      <div className="status-count">{count}</div>
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {/* Monthly Breakdown */}
      {monthlyBreakdown && (
        <div className="report-section">
          <h3>Monatliche Übersicht {monthlyBreakdown.year}</h3>
          
          {/* Totals */}
          <div className="yearly-totals">
            <Card>
              <CardContent>
                <div className="totals-grid">
                  <div className="total-item">
                    <span className="total-label">Gesamt Aufträge:</span>
                    <span className="total-value">{monthlyBreakdown.totals.orders}</span>
                  </div>
                  <div className="total-item">
                    <span className="total-label">Gesamtstunden:</span>
                    <span className="total-value">{monthlyBreakdown.totals.hours.toFixed(2)}</span>
                  </div>
                  <div className="total-item">
                    <span className="total-label">Gesamtumsatz:</span>
                    <span className="total-value">{formatCurrency(monthlyBreakdown.totals.revenue)}</span>
                  </div>
                  <div className="total-item">
                    <span className="total-label">Materialkosten:</span>
                    <span className="total-value">{formatCurrency(monthlyBreakdown.totals.material_cost)}</span>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Monthly Table */}
          <Card className="monthly-card">
            <CardHeader>
              <CardTitle>Monatliche Details</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="monthly-table">
                <table>
                  <thead>
                    <tr>
                      <th>Monat</th>
                      <th>Aufträge</th>
                      <th>Stunden</th>
                      <th>Umsatz</th>
                      <th>Materialkosten</th>
                    </tr>
                  </thead>
                  <tbody>
                    {monthlyBreakdown.monthly_data.map((month) => (
                      <tr key={month.month}>
                        <td className="month-name">{month.month_name}</td>
                        <td>{month.orders_count}</td>
                        <td>{month.total_hours.toFixed(2)}</td>
                        <td>{formatCurrency(month.total_revenue)}</td>
                        <td>{formatCurrency(month.total_material_cost)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
