import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { Building2, Users, ShoppingCart, TrendingUp, Plus, Edit, Trash2, Eye, Key, Shield } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { toast } from 'sonner';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

export function OwnerDashboard() {
  const [overview, setOverview] = useState(null);
  const [tenants, setTenants] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showCreateDialog, setShowCreateDialog] = useState(false);
  const [showEditDialog, setShowEditDialog] = useState(false);
  const [showStatsDialog, setShowStatsDialog] = useState(false);
  const [selectedTenant, setSelectedTenant] = useState(null);
  const [tenantStats, setTenantStats] = useState(null);
  const [showCredentialsDialog, setShowCredentialsDialog] = useState(false);
  const [tenantCredentials, setTenantCredentials] = useState({
    admin_username: '',
    admin_password: '',
    reset_password: false
  });
  
  const [newTenant, setNewTenant] = useState({
    name: '',
    company_name: '',
    address: '',
    contact_email: '',
    contact_phone: '',
    subscription_plan: 'trial',
    owner_notes: ''
  });

  useEffect(() => {
    fetchDashboardData();
  }, []);

  const fetchDashboardData = async () => {
    try {
      setLoading(true);
      const token = localStorage.getItem('token');
      const headers = { Authorization: `Bearer ${token}` };

      // Fetch overview and tenants
      const [overviewRes, tenantsRes] = await Promise.all([
        axios.get(`${API}/owner/dashboard/overview`, { headers }),
        axios.get(`${API}/owner/tenants`, { headers })
      ]);

      setOverview(overviewRes.data);
      setTenants(tenantsRes.data);
    } catch (error) {
      console.error('Error fetching dashboard data:', error);
      toast.error('Fehler beim Laden der Dashboard-Daten');
    } finally {
      setLoading(false);
    }
  };

  const handleCreateTenant = async (e) => {
    e.preventDefault();
    try {
      const token = localStorage.getItem('token');
      await axios.post(`${API}/owner/tenants`, newTenant, {
        headers: { Authorization: `Bearer ${token}` }
      });
      
      toast.success('Tenant erfolgreich erstellt');
      setShowCreateDialog(false);
      setNewTenant({
        name: '',
        company_name: '',
        address: '',
        contact_email: '',
        contact_phone: '',
        subscription_plan: 'trial',
        owner_notes: ''
      });
      fetchDashboardData();
    } catch (error) {
      console.error('Error creating tenant:', error);
      toast.error('Fehler beim Erstellen des Tenants');
    }
  };

  const handleUpdateTenant = async (e) => {
    e.preventDefault();
    try {
      const token = localStorage.getItem('token');
      await axios.put(`${API}/owner/tenants/${selectedTenant.id}`, selectedTenant, {
        headers: { Authorization: `Bearer ${token}` }
      });
      
      toast.success('Tenant erfolgreich aktualisiert');
      setShowEditDialog(false);
      setSelectedTenant(null);
      fetchDashboardData();
    } catch (error) {
      console.error('Error updating tenant:', error);
      toast.error('Fehler beim Aktualisieren des Tenants');
    }
  };

  const handleDeactivateTenant = async (tenantId, tenantName) => {
    if (!window.confirm(`Möchten Sie den Tenant "${tenantName}" wirklich deaktivieren?`)) {
      return;
    }

    try {
      const token = localStorage.getItem('token');
      await axios.delete(`${API}/owner/tenants/${tenantId}`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      
      toast.success('Tenant deaktiviert');
      fetchDashboardData();
    } catch (error) {
      console.error('Error deactivating tenant:', error);
      toast.error('Fehler beim Deaktivieren des Tenants');
    }
  };

  const handleViewStats = async (tenant) => {
    try {
      const token = localStorage.getItem('token');
      const response = await axios.get(`${API}/owner/tenants/${tenant.id}/stats`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      
      setTenantStats(response.data);
      setSelectedTenant(tenant);
      setShowStatsDialog(true);
    } catch (error) {
      console.error('Error fetching tenant stats:', error);
      toast.error('Fehler beim Laden der Statistiken');
    }
  };

  const handleTenantCredentials = async (tenant) => {
    setSelectedTenant(tenant);
    setTenantCredentials({
      admin_username: '',
      admin_password: '',
      reset_password: false
    });
    setShowCredentialsDialog(true);
  };

  const handleCredentialsUpdate = async (e) => {
    e.preventDefault();
    
    if (!tenantCredentials.admin_password || tenantCredentials.admin_password.length < 6) {
      toast.error('Passwort muss mindestens 6 Zeichen lang sein');
      return;
    }

    try {
      const token = localStorage.getItem('token');
      
      await axios.put(`${API}/owner/tenants/${selectedTenant.id}/credentials`, {
        admin_password: tenantCredentials.admin_password,
        reset_existing: tenantCredentials.reset_password
      }, {
        headers: { Authorization: `Bearer ${token}` }
      });

      toast.success('Tenant-Anmeldedaten erfolgreich aktualisiert');
      setShowCredentialsDialog(false);
      setTenantCredentials({ admin_username: '', admin_password: '', reset_password: false });
      
      // Refresh tenant list
      fetchDashboardData();
    } catch (error) {
      console.error('Error updating credentials:', error);
      toast.error(error.response?.data?.detail || 'Fehler beim Aktualisieren der Anmeldedaten');
    }
  };

  const getStatusBadge = (status) => {
    const badges = {
      active: 'status-active',
      suspended: 'status-suspended',
      cancelled: 'status-cancelled',
      expired: 'status-expired'
    };
    return badges[status] || 'status-default';
  };

  const getPlanBadge = (plan) => {
    const badges = {
      trial: 'plan-trial',
      basic: 'plan-basic',
      professional: 'plan-professional',
      enterprise: 'plan-enterprise'
    };
    return badges[plan] || 'plan-default';
  };

  if (loading) {
    return (
      <div className="owner-dashboard loading">
        <p>Laden...</p>
      </div>
    );
  }

  return (
    <div className="owner-dashboard">
      <div className="dashboard-header">
        <h1>Owner Dashboard</h1>
        <Button onClick={() => setShowCreateDialog(true)}>
          <Plus size={20} />
          Neuer Tenant
        </Button>
      </div>

      {/* Overview Stats */}
      {overview && (
        <div className="stats-grid">
          <Card>
            <CardHeader>
              <CardTitle>
                <Building2 size={24} />
                Tenants
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="stat-value">{overview.total_tenants}</div>
              <div className="stat-detail">
                {overview.active_tenants} aktiv, {overview.inactive_tenants} inaktiv
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>
                <Users size={24} />
                Benutzer
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="stat-value">{overview.total_users}</div>
              <div className="stat-detail">Gesamt</div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>
                <ShoppingCart size={24} />
                Aufträge
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="stat-value">{overview.total_orders}</div>
              <div className="stat-detail">Gesamt</div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>
                <TrendingUp size={24} />
                Subscriptions
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="subscription-stats">
                <div>Trial: {overview.subscription_stats.trial}</div>
                <div>Basic: {overview.subscription_stats.basic}</div>
                <div>Professional: {overview.subscription_stats.professional}</div>
                <div>Enterprise: {overview.subscription_stats.enterprise}</div>
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {/* Tenants List */}
      <Card className="tenants-card">
        <CardHeader>
          <CardTitle>Alle Tenants ({tenants.length})</CardTitle>
          <CardDescription>Verwaltung aller Firmen und deren Subscriptions</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="tenants-table">
            <table>
              <thead>
                <tr>
                  <th>Firma</th>
                  <th>Kontakt</th>
                  <th>Plan</th>
                  <th>Status</th>
                  <th>Benutzer</th>
                  <th>Aufträge</th>
                  <th>Aktionen</th>
                </tr>
              </thead>
              <tbody>
                {tenants.map((tenant) => (
                  <tr key={tenant.id} className={!tenant.is_active ? 'tenant-inactive' : ''}>
                    <td>
                      <div className="tenant-name">{tenant.name}</div>
                      {tenant.company_name && (
                        <div className="tenant-company">{tenant.company_name}</div>
                      )}
                    </td>
                    <td>
                      {tenant.contact_email && (
                        <div className="tenant-contact">{tenant.contact_email}</div>
                      )}
                      {tenant.contact_phone && (
                        <div className="tenant-phone">{tenant.contact_phone}</div>
                      )}
                    </td>
                    <td>
                      <span className={`plan-badge ${getPlanBadge(tenant.subscription_plan)}`}>
                        {tenant.subscription_plan}
                      </span>
                    </td>
                    <td>
                      <span className={`status-badge ${getStatusBadge(tenant.subscription_status)}`}>
                        {tenant.subscription_status}
                      </span>
                    </td>
                    <td>{tenant.user_count}</td>
                    <td>{tenant.order_count}</td>
                    <td>
                      <div className="action-buttons">
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => handleViewStats(tenant)}
                          title="Statistiken"
                        >
                          <Eye size={16} />
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => handleTenantCredentials(tenant)}
                          title="Anmeldedaten verwalten"
                          className="credentials-button"
                        >
                          <Key size={16} />
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => {
                            setSelectedTenant(tenant);
                            setShowEditDialog(true);
                          }}
                          title="Bearbeiten"
                        >
                          <Edit size={16} />
                        </Button>
                        {tenant.is_active && (
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => handleDeactivateTenant(tenant.id, tenant.name)}
                            title="Deaktivieren"
                          >
                            <Trash2 size={16} />
                          </Button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      {/* Create Tenant Dialog */}
      <Dialog open={showCreateDialog} onOpenChange={setShowCreateDialog}>
        <DialogContent className="tenant-dialog">
          <DialogHeader>
            <DialogTitle>Neuer Tenant erstellen</DialogTitle>
            <DialogDescription>Erstellen Sie einen neuen Tenant für eine Firma</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleCreateTenant} className="tenant-form">
            <div className="form-row">
              <div className="form-group">
                <Label htmlFor="name">Firmenname *</Label>
                <Input
                  id="name"
                  value={newTenant.name}
                  onChange={(e) => setNewTenant({ ...newTenant, name: e.target.value })}
                  required
                />
              </div>
              <div className="form-group">
                <Label htmlFor="company_name">Offizieller Name</Label>
                <Input
                  id="company_name"
                  value={newTenant.company_name}
                  onChange={(e) => setNewTenant({ ...newTenant, company_name: e.target.value })}
                />
              </div>
            </div>

            <div className="form-group">
              <Label htmlFor="address">Adresse</Label>
              <Input
                id="address"
                value={newTenant.address}
                onChange={(e) => setNewTenant({ ...newTenant, address: e.target.value })}
              />
            </div>

            <div className="form-row">
              <div className="form-group">
                <Label htmlFor="contact_email">Kontakt E-Mail</Label>
                <Input
                  id="contact_email"
                  type="email"
                  value={newTenant.contact_email}
                  onChange={(e) => setNewTenant({ ...newTenant, contact_email: e.target.value })}
                />
              </div>
              <div className="form-group">
                <Label htmlFor="contact_phone">Telefon</Label>
                <Input
                  id="contact_phone"
                  value={newTenant.contact_phone}
                  onChange={(e) => setNewTenant({ ...newTenant, contact_phone: e.target.value })}
                />
              </div>
            </div>

            <div className="form-group">
              <Label htmlFor="subscription_plan">Subscription Plan</Label>
              <select
                id="subscription_plan"
                value={newTenant.subscription_plan}
                onChange={(e) => setNewTenant({ ...newTenant, subscription_plan: e.target.value })}
                className="form-select"
              >
                <option value="trial">Trial</option>
                <option value="basic">Basic</option>
                <option value="professional">Professional</option>
                <option value="enterprise">Enterprise</option>
              </select>
            </div>

            <div className="form-group">
              <Label htmlFor="owner_notes">Notizen</Label>
              <textarea
                id="owner_notes"
                value={newTenant.owner_notes}
                onChange={(e) => setNewTenant({ ...newTenant, owner_notes: e.target.value })}
                className="form-textarea"
                rows="3"
              />
            </div>

            <div className="dialog-actions">
              <Button type="button" variant="outline" onClick={() => setShowCreateDialog(false)}>
                Abbrechen
              </Button>
              <Button type="submit">Erstellen</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Edit Tenant Dialog */}
      {selectedTenant && (
        <Dialog open={showEditDialog} onOpenChange={setShowEditDialog}>
          <DialogContent className="tenant-dialog">
            <DialogHeader>
              <DialogTitle>Tenant bearbeiten</DialogTitle>
              <DialogDescription>Bearbeiten Sie die Tenant-Informationen</DialogDescription>
            </DialogHeader>
            <form onSubmit={handleUpdateTenant} className="tenant-form">
              <div className="form-row">
                <div className="form-group">
                  <Label htmlFor="edit_name">Firmenname</Label>
                  <Input
                    id="edit_name"
                    value={selectedTenant.name}
                    onChange={(e) => setSelectedTenant({ ...selectedTenant, name: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <Label htmlFor="edit_company_name">Offizieller Name</Label>
                  <Input
                    id="edit_company_name"
                    value={selectedTenant.company_name || ''}
                    onChange={(e) => setSelectedTenant({ ...selectedTenant, company_name: e.target.value })}
                  />
                </div>
              </div>

              <div className="form-group">
                <Label htmlFor="edit_address">Adresse</Label>
                <Input
                  id="edit_address"
                  value={selectedTenant.address || ''}
                  onChange={(e) => setSelectedTenant({ ...selectedTenant, address: e.target.value })}
                />
              </div>

              <div className="form-row">
                <div className="form-group">
                  <Label htmlFor="edit_contact_email">Kontakt E-Mail</Label>
                  <Input
                    id="edit_contact_email"
                    type="email"
                    value={selectedTenant.contact_email || ''}
                    onChange={(e) => setSelectedTenant({ ...selectedTenant, contact_email: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <Label htmlFor="edit_contact_phone">Telefon</Label>
                  <Input
                    id="edit_contact_phone"
                    value={selectedTenant.contact_phone || ''}
                    onChange={(e) => setSelectedTenant({ ...selectedTenant, contact_phone: e.target.value })}
                  />
                </div>
              </div>

              <div className="form-row">
                <div className="form-group">
                  <Label htmlFor="edit_subscription_plan">Subscription Plan</Label>
                  <select
                    id="edit_subscription_plan"
                    value={selectedTenant.subscription_plan}
                    onChange={(e) => setSelectedTenant({ ...selectedTenant, subscription_plan: e.target.value })}
                    className="form-select"
                  >
                    <option value="trial">Trial</option>
                    <option value="basic">Basic</option>
                    <option value="professional">Professional</option>
                    <option value="enterprise">Enterprise</option>
                  </select>
                </div>
                <div className="form-group">
                  <Label htmlFor="edit_subscription_status">Status</Label>
                  <select
                    id="edit_subscription_status"
                    value={selectedTenant.subscription_status}
                    onChange={(e) => setSelectedTenant({ ...selectedTenant, subscription_status: e.target.value })}
                    className="form-select"
                  >
                    <option value="active">Active</option>
                    <option value="suspended">Suspended</option>
                    <option value="cancelled">Cancelled</option>
                    <option value="expired">Expired</option>
                  </select>
                </div>
              </div>

              <div className="form-group">
                <Label htmlFor="edit_owner_notes">Notizen</Label>
                <textarea
                  id="edit_owner_notes"
                  value={selectedTenant.owner_notes || ''}
                  onChange={(e) => setSelectedTenant({ ...selectedTenant, owner_notes: e.target.value })}
                  className="form-textarea"
                  rows="3"
                />
              </div>

              <div className="dialog-actions">
                <Button type="button" variant="outline" onClick={() => setShowEditDialog(false)}>
                  Abbrechen
                </Button>
                <Button type="submit">Speichern</Button>
              </div>
            </form>
          </DialogContent>
        </Dialog>
      )}

      {/* Stats Dialog */}
      {tenantStats && (
        <Dialog open={showStatsDialog} onOpenChange={setShowStatsDialog}>
          <DialogContent className="stats-dialog">
            <DialogHeader>
              <DialogTitle>Statistiken: {selectedTenant?.name}</DialogTitle>
              <DialogDescription>Detaillierte Statistiken für diesen Tenant</DialogDescription>
            </DialogHeader>
            <div className="stats-content">
              <div className="stats-section">
                <h3>Benutzer</h3>
                <div className="stats-grid-small">
                  <div>Total: {tenantStats.users.total}</div>
                  <div>Aktiv: {tenantStats.users.active}</div>
                </div>
                <div className="stats-roles">
                  <h4>Nach Rolle:</h4>
                  {Object.entries(tenantStats.users.by_role).map(([role, count]) => (
                    <div key={role}>{role}: {count}</div>
                  ))}
                </div>
              </div>

              <div className="stats-section">
                <h3>Aufträge</h3>
                <div className="stats-grid-small">
                  <div>Total: {tenantStats.orders.total}</div>
                  <div>Archiviert: {tenantStats.orders.archived}</div>
                </div>
                <div className="stats-status">
                  <h4>Nach Status:</h4>
                  {Object.entries(tenantStats.orders.by_status).map(([status, count]) => (
                    <div key={status}>{status}: {count}</div>
                  ))}
                </div>
              </div>

              <div className="stats-section">
                <h3>Ressourcen</h3>
                <div className="stats-list">
                  <div>Material Pool: {tenantStats.material_pool_items}</div>
                  <div>Lieferanten: {tenantStats.suppliers}</div>
                  <div>Kunden: {tenantStats.customers}</div>
                </div>
              </div>
            </div>
          </DialogContent>
        </Dialog>
      )}

      {/* Tenant Credentials Management Dialog */}
      {showCredentialsDialog && selectedTenant && (
        <Dialog open={showCredentialsDialog} onOpenChange={setShowCredentialsDialog}>
          <DialogContent className="credentials-dialog">
            <DialogHeader>
              <DialogTitle>
                <Shield size={20} />
                Anmeldedaten verwalten - {selectedTenant.name}
              </DialogTitle>
              <DialogDescription>
                Setzen Sie ein neues Passwort für den Administrator-Account dieses Tenants
              </DialogDescription>
            </DialogHeader>
            
            <form onSubmit={handleCredentialsUpdate} className="credentials-form">
              <div className="credentials-info">
                <div className="info-row">
                  <span className="info-label">Tenant:</span>
                  <span className="info-value">{selectedTenant.name}</span>
                </div>
                <div className="info-row">
                  <span className="info-label">Admin-Benutzer:</span>
                  <span className="info-value">
                    {selectedTenant.name.toLowerCase().replace(/\s+/g, '_')}_admin
                  </span>
                </div>
              </div>

              <div className="form-group">
                <Label htmlFor="tenant-admin-password">Neues Admin-Passwort *</Label>
                <Input
                  id="tenant-admin-password"
                  type="password"
                  value={tenantCredentials.admin_password}
                  onChange={(e) => setTenantCredentials({
                    ...tenantCredentials,
                    admin_password: e.target.value
                  })}
                  required
                  placeholder="Mindestens 6 Zeichen"
                  minLength="6"
                />
              </div>

              <div className="form-group">
                <label className="checkbox-label">
                  <input
                    type="checkbox"
                    checked={tenantCredentials.reset_password}
                    onChange={(e) => setTenantCredentials({
                      ...tenantCredentials,
                      reset_password: e.target.checked
                    })}
                  />
                  <span>Bestehende Anmeldung zurücksetzen (User wird ausgeloggt)</span>
                </label>
              </div>

              <div className="credentials-actions">
                <Button
                  type="button"
                  variant="ghost"
                  onClick={() => setShowCredentialsDialog(false)}
                >
                  Abbrechen
                </Button>
                <Button
                  type="submit"
                  disabled={!tenantCredentials.admin_password}
                  className="credentials-submit"
                >
                  <Key size={16} />
                  Passwort aktualisieren
                </Button>
              </div>
            </form>
          </DialogContent>
        </Dialog>
      )}
    </div>
  );
}
