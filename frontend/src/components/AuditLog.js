import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { FileText, Filter, RefreshCw, TrendingUp } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { toast } from 'sonner';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

export function AuditLog() {
  const [logs, setLogs] = useState([]);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [filters, setFilters] = useState({
    action: '',
    resource_type: '',
    user_id: '',
    limit: 100
  });

  useEffect(() => {
    fetchLogs();
    fetchStats();
  }, []);

  const fetchLogs = async () => {
    try {
      setLoading(true);
      const token = localStorage.getItem('token');
      
      // Build query params
      const params = new URLSearchParams();
      if (filters.action) params.append('action', filters.action);
      if (filters.resource_type) params.append('resource_type', filters.resource_type);
      if (filters.user_id) params.append('user_id', filters.user_id);
      params.append('limit', filters.limit);
      
      const response = await axios.get(`${API}/audit-logs?${params.toString()}`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      
      setLogs(response.data);
    } catch (error) {
      console.error('Error fetching logs:', error);
      toast.error('Fehler beim Laden der Audit-Logs');
    } finally {
      setLoading(false);
    }
  };

  const fetchStats = async () => {
    try {
      const token = localStorage.getItem('token');
      const response = await axios.get(`${API}/audit-logs/stats`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setStats(response.data);
    } catch (error) {
      console.error('Error fetching stats:', error);
    }
  };

  const handleApplyFilters = () => {
    fetchLogs();
  };

  const handleClearFilters = () => {
    setFilters({
      action: '',
      resource_type: '',
      user_id: '',
      limit: 100
    });
    setTimeout(() => fetchLogs(), 100);
  };

  const getActionBadge = (action) => {
    const badges = {
      user_login: { class: 'action-login', label: 'Login' },
      user_created: { class: 'action-create', label: 'Benutzer erstellt' },
      user_updated: { class: 'action-update', label: 'Benutzer aktualisiert' },
      user_deactivated: { class: 'action-delete', label: 'Benutzer deaktiviert' },
      password_reset: { class: 'action-reset', label: 'Passwort zurückgesetzt' },
      order_created: { class: 'action-create', label: 'Auftrag erstellt' },
      order_updated: { class: 'action-update', label: 'Auftrag aktualisiert' }
    };
    
    const badge = badges[action] || { class: 'action-default', label: action };
    return <span className={`action-badge ${badge.class}`}>{badge.label}</span>;
  };

  const getResourceTypeBadge = (type) => {
    const badges = {
      user: 'resource-user',
      order: 'resource-order',
      tenant: 'resource-tenant',
      material: 'resource-material'
    };
    return badges[type] || 'resource-default';
  };

  const formatDate = (dateString) => {
    if (!dateString) return '-';
    const date = new Date(dateString);
    return date.toLocaleString('de-DE', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit'
    });
  };

  if (loading) {
    return (
      <div className="audit-log loading">
        <p>Laden...</p>
      </div>
    );
  }

  return (
    <div className="audit-log">
      <div className="section-header">
        <div className="section-title">
          <FileText size={24} />
          <h2>Audit-Log</h2>
        </div>
        <Button onClick={() => { fetchLogs(); fetchStats(); }}>
          <RefreshCw size={20} />
          Aktualisieren
        </Button>
      </div>

      {/* Statistics */}
      {stats && (
        <div className="stats-row">
          <Card className="stats-card">
            <CardHeader>
              <CardTitle>Gesamt-Einträge</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="stat-value">{stats.total_logs}</div>
            </CardContent>
          </Card>

          <Card className="stats-card">
            <CardHeader>
              <CardTitle>Aktionen</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="stats-list">
                {Object.entries(stats.by_action).slice(0, 5).map(([action, count]) => (
                  <div key={action} className="stats-item">
                    <span>{action}:</span>
                    <span className="stats-count">{count}</span>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>

          <Card className="stats-card">
            <CardHeader>
              <CardTitle>Top Benutzer</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="stats-list">
                {stats.top_users.slice(0, 5).map((user) => (
                  <div key={user.username} className="stats-item">
                    <span>{user.username}:</span>
                    <span className="stats-count">{user.count}</span>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {/* Filters */}
      <Card className="filters-card">
        <CardHeader>
          <CardTitle>
            <Filter size={20} />
            Filter
          </CardTitle>
          <CardDescription>Filtern Sie die Audit-Logs nach Kriterien</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="filters-form">
            <div className="form-row">
              <div className="form-group">
                <Label htmlFor="filter_action">Aktion</Label>
                <select
                  id="filter_action"
                  value={filters.action}
                  onChange={(e) => setFilters({ ...filters, action: e.target.value })}
                  className="form-select"
                >
                  <option value="">Alle Aktionen</option>
                  <option value="user_login">Login</option>
                  <option value="user_created">Benutzer erstellt</option>
                  <option value="user_updated">Benutzer aktualisiert</option>
                  <option value="user_deactivated">Benutzer deaktiviert</option>
                  <option value="password_reset">Passwort zurückgesetzt</option>
                  <option value="order_created">Auftrag erstellt</option>
                  <option value="order_updated">Auftrag aktualisiert</option>
                </select>
              </div>

              <div className="form-group">
                <Label htmlFor="filter_resource_type">Ressourcen-Typ</Label>
                <select
                  id="filter_resource_type"
                  value={filters.resource_type}
                  onChange={(e) => setFilters({ ...filters, resource_type: e.target.value })}
                  className="form-select"
                >
                  <option value="">Alle Typen</option>
                  <option value="user">Benutzer</option>
                  <option value="order">Auftrag</option>
                  <option value="tenant">Tenant</option>
                  <option value="material">Material</option>
                </select>
              </div>

              <div className="form-group">
                <Label htmlFor="filter_limit">Anzahl Einträge</Label>
                <Input
                  id="filter_limit"
                  type="number"
                  value={filters.limit}
                  onChange={(e) => setFilters({ ...filters, limit: parseInt(e.target.value) })}
                  min="10"
                  max="500"
                />
              </div>
            </div>

            <div className="filter-actions">
              <Button variant="outline" onClick={handleClearFilters}>
                Filter zurücksetzen
              </Button>
              <Button onClick={handleApplyFilters}>
                Filter anwenden
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Logs Table */}
      <Card className="logs-card">
        <CardHeader>
          <CardTitle>Audit-Einträge ({logs.length})</CardTitle>
          <CardDescription>Chronologische Liste aller System-Aktionen</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="logs-table">
            <table>
              <thead>
                <tr>
                  <th>Zeitstempel</th>
                  <th>Benutzer</th>
                  <th>Aktion</th>
                  <th>Ressource</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {logs.map((log) => (
                  <tr key={log.id}>
                    <td className="log-timestamp">{formatDate(log.created_at)}</td>
                    <td className="log-user">{log.username}</td>
                    <td>{getActionBadge(log.action)}</td>
                    <td>
                      <span className={`resource-badge ${getResourceTypeBadge(log.resource_type)}`}>
                        {log.resource_type}
                      </span>
                    </td>
                    <td className="log-details">
                      {log.details && (
                        <pre className="details-json">
                          {JSON.stringify(log.details, null, 2)}
                        </pre>
                      )}
                    </td>
                  </tr>
                ))}
                {logs.length === 0 && (
                  <tr>
                    <td colSpan="5" className="empty-logs">
                      Keine Audit-Logs gefunden
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
