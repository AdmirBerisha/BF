import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { Building2, Save, TrendingUp, Users, ShoppingCart, FileText, Upload, X, Image as ImageIcon } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { toast } from 'sonner';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

export function TenantSettings() {
  const [settings, setSettings] = useState(null);
  const [statistics, setStatistics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [logoUrl, setLogoUrl] = useState(null);
  const [logoUploading, setLogoUploading] = useState(false);
  const [dragActive, setDragActive] = useState(false);

  useEffect(() => {
    fetchSettings();
    fetchStatistics();
    fetchLogo();
  }, []);

  const fetchSettings = async () => {
    try {
      setLoading(true);
      const token = localStorage.getItem('token');
      const response = await axios.get(`${API}/tenant/settings`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setSettings(response.data);
    } catch (error) {
      console.error('Error fetching settings:', error);
      toast.error('Fehler beim Laden der Einstellungen');
    } finally {
      setLoading(false);
    }
  };

  const fetchStatistics = async () => {
    try {
      const token = localStorage.getItem('token');
      const response = await axios.get(`${API}/tenant/statistics`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setStatistics(response.data);
    } catch (error) {
      console.error('Error fetching statistics:', error);
    }
  };

  const fetchLogo = async () => {
    try {
      const token = localStorage.getItem('token');
      const response = await axios.get(`${API}/settings/logo`, {
        headers: { Authorization: `Bearer ${token}` },
        responseType: 'blob'
      });
      const url = URL.createObjectURL(response.data);
      setLogoUrl(url);
    } catch (error) {
      // No logo uploaded yet, that's fine
      if (error.response?.status !== 404) {
        console.error('Error fetching logo:', error);
      }
    }
  };

  const handleLogoDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setDragActive(true);
    } else if (e.type === 'dragleave') {
      setDragActive(false);
    }
  };

  const handleLogoDrop = async (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    
    const files = e.dataTransfer.files;
    if (files && files[0]) {
      await uploadLogo(files[0]);
    }
  };

  const handleLogoFileSelect = async (e) => {
    const files = e.target.files;
    if (files && files[0]) {
      await uploadLogo(files[0]);
    }
  };

  const uploadLogo = async (file) => {
    const fileName = file.name.toLowerCase();
    if (!fileName.endsWith('.png') && !fileName.endsWith('.jpg') && 
        !fileName.endsWith('.jpeg') && !fileName.endsWith('.svg')) {
      toast.error('Bitte laden Sie eine PNG, JPG, JPEG oder SVG Datei hoch');
      return;
    }

    if (file.size > 2 * 1024 * 1024) {
      toast.error('Datei ist zu groß. Maximal 2MB erlaubt');
      return;
    }

    setLogoUploading(true);
    const formData = new FormData();
    formData.append('file', file);

    try {
      const token = localStorage.getItem('token');
      await axios.post(`${API}/settings/logo`, formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
          'Authorization': `Bearer ${token}`
        },
      });
      toast.success('Logo erfolgreich hochgeladen');
      await fetchLogo();
    } catch (error) {
      console.error('Error uploading logo:', error);
      toast.error(error.response?.data?.detail || 'Fehler beim Hochladen des Logos');
    } finally {
      setLogoUploading(false);
    }
  };

  const handleDeleteLogo = async () => {
    if (!window.confirm('Möchten Sie das Logo wirklich löschen?')) {
      return;
    }

    try {
      const token = localStorage.getItem('token');
      await axios.delete(`${API}/settings/logo`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      toast.success('Logo erfolgreich gelöscht');
      setLogoUrl(null);
      // Notify App.js to refresh logo
      window.dispatchEvent(new Event('logoUpdated'));
    } catch (error) {
      console.error('Error deleting logo:', error);
      toast.error(error.response?.data?.detail || 'Fehler beim Löschen des Logos');
    }
  };

  const handleSaveSettings = async (e) => {
    e.preventDefault();
    try {
      setSaving(true);
      const token = localStorage.getItem('token');
      
      const updateData = {
        name: settings.name,
        company_name: settings.company_name,
        address: settings.address,
        contact_email: settings.contact_email,
        contact_phone: settings.contact_phone
      };
      
      await axios.put(`${API}/tenant/settings`, updateData, {
        headers: { Authorization: `Bearer ${token}` }
      });
      
      toast.success('Einstellungen erfolgreich gespeichert');
      fetchSettings();
    } catch (error) {
      console.error('Error saving settings:', error);
      toast.error('Fehler beim Speichern der Einstellungen');
    } finally {
      setSaving(false);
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
      <div className="tenant-settings loading">
        <p>Laden...</p>
      </div>
    );
  }

  return (
    <div className="tenant-settings">
      <div className="section-header">
        <div className="section-title">
          <Building2 size={24} />
          <h2>Firmen-Einstellungen</h2>
        </div>
      </div>

      {/* Statistics Dashboard */}
      {statistics && (
        <div className="dashboard-section">
          <h3>Übersicht</h3>
          <div className="stats-grid">
            <Card className="stat-card">
              <CardHeader>
                <CardTitle>
                  <Users size={20} />
                  Benutzer
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="stat-main">{statistics.users.total}</div>
                <div className="stat-detail">
                  {statistics.users.active} aktiv
                </div>
                <div className="stat-breakdown">
                  {Object.entries(statistics.users.by_role).map(([role, count]) => (
                    <div key={role} className="breakdown-item">
                      <span>{role}:</span>
                      <span>{count}</span>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>

            <Card className="stat-card">
              <CardHeader>
                <CardTitle>
                  <ShoppingCart size={20} />
                  Aufträge
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="stat-main">{statistics.orders.total}</div>
                <div className="stat-detail">
                  {statistics.recent_activity.orders_last_30_days} in letzten 30 Tagen
                </div>
                <div className="stat-breakdown">
                  {Object.entries(statistics.orders.by_status).slice(0, 4).map(([status, count]) => (
                    <div key={status} className="breakdown-item">
                      <span>{status}:</span>
                      <span>{count}</span>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>

            <Card className="stat-card">
              <CardHeader>
                <CardTitle>
                  <TrendingUp size={20} />
                  Finanzen
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="stat-main">{formatCurrency(statistics.financial.total_revenue)}</div>
                <div className="stat-detail">
                  {statistics.financial.total_hours.toFixed(2)} Stunden
                </div>
              </CardContent>
            </Card>

            <Card className="stat-card">
              <CardHeader>
                <CardTitle>
                  <FileText size={20} />
                  Ressourcen
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="stat-breakdown">
                  <div className="breakdown-item">
                    <span>Material-Pool:</span>
                    <span>{statistics.resources.material_pool_items}</span>
                  </div>
                  <div className="breakdown-item">
                    <span>Lieferanten:</span>
                    <span>{statistics.resources.suppliers}</span>
                  </div>
                  <div className="breakdown-item">
                    <span>Kunden:</span>
                    <span>{statistics.resources.customers}</span>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      {/* Logo Upload Section */}
      <Card className="logo-upload-card">
        <CardHeader>
          <CardTitle>
            <ImageIcon size={20} />
            Firmen-Logo
          </CardTitle>
          <CardDescription>
            Laden Sie Ihr Firmen-Logo hoch. Es wird im Header der Anwendung angezeigt.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="logo-upload-section">
            {logoUrl ? (
              <div className="logo-preview-container">
                <div className="logo-preview">
                  <img src={logoUrl} alt="Firmen-Logo" />
                </div>
                <Button
                  variant="destructive"
                  size="sm"
                  onClick={handleDeleteLogo}
                  className="delete-logo-btn"
                >
                  <X size={16} />
                  Logo löschen
                </Button>
              </div>
            ) : (
              <div
                className={`logo-dropzone ${dragActive ? 'drag-active' : ''} ${logoUploading ? 'uploading' : ''}`}
                onDragEnter={handleLogoDrag}
                onDragLeave={handleLogoDrag}
                onDragOver={handleLogoDrag}
                onDrop={handleLogoDrop}
                onClick={() => document.getElementById('logoFileInput').click()}
              >
                <input
                  id="logoFileInput"
                  type="file"
                  accept=".png,.jpg,.jpeg,.svg"
                  onChange={handleLogoFileSelect}
                  style={{ display: 'none' }}
                />
                <Upload className="upload-icon" size={48} />
                <p className="dropzone-text">
                  {logoUploading ? 'Logo wird hochgeladen...' : 'Logo hier ablegen oder klicken zum Durchsuchen'}
                </p>
                <p className="dropzone-hint">PNG, JPG, JPEG oder SVG (max. 2MB)</p>
              </div>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Settings Form */}
      {settings && (
        <Card className="settings-card">
          <CardHeader>
            <CardTitle>Firmen-Informationen</CardTitle>
            <CardDescription>Bearbeiten Sie Ihre Firmen-Details</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSaveSettings} className="settings-form">
              <div className="form-row">
                <div className="form-group">
                  <Label htmlFor="name">Firmenname *</Label>
                  <Input
                    id="name"
                    value={settings.name || ''}
                    onChange={(e) => setSettings({ ...settings, name: e.target.value })}
                    required
                  />
                </div>
                <div className="form-group">
                  <Label htmlFor="company_name">Offizieller Name</Label>
                  <Input
                    id="company_name"
                    value={settings.company_name || ''}
                    onChange={(e) => setSettings({ ...settings, company_name: e.target.value })}
                  />
                </div>
              </div>

              <div className="form-group">
                <Label htmlFor="address">Adresse</Label>
                <Input
                  id="address"
                  value={settings.address || ''}
                  onChange={(e) => setSettings({ ...settings, address: e.target.value })}
                />
              </div>

              <div className="form-row">
                <div className="form-group">
                  <Label htmlFor="contact_email">Kontakt E-Mail</Label>
                  <Input
                    id="contact_email"
                    type="email"
                    value={settings.contact_email || ''}
                    onChange={(e) => setSettings({ ...settings, contact_email: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <Label htmlFor="contact_phone">Telefon</Label>
                  <Input
                    id="contact_phone"
                    value={settings.contact_phone || ''}
                    onChange={(e) => setSettings({ ...settings, contact_phone: e.target.value })}
                  />
                </div>
              </div>

              <div className="info-section">
                <h4>Subscription-Information</h4>
                <div className="info-grid">
                  <div className="info-item">
                    <span className="info-label">Plan:</span>
                    <span className="info-value">
                      <span className={`plan-badge plan-${settings.subscription_plan}`}>
                        {settings.subscription_plan}
                      </span>
                    </span>
                  </div>
                  <div className="info-item">
                    <span className="info-label">Status:</span>
                    <span className="info-value">
                      <span className={`status-badge status-${settings.subscription_status}`}>
                        {settings.subscription_status}
                      </span>
                    </span>
                  </div>
                  <div className="info-item">
                    <span className="info-label">Erstellt am:</span>
                    <span className="info-value">
                      {settings.created_at ? new Date(settings.created_at).toLocaleDateString('de-DE') : '-'}
                    </span>
                  </div>
                  <div className="info-item">
                    <span className="info-label">Tenant ID:</span>
                    <span className="info-value">{settings.id}</span>
                  </div>
                </div>
              </div>

              <div className="form-actions">
                <Button type="submit" disabled={saving}>
                  <Save size={16} />
                  {saving ? 'Speichert...' : 'Änderungen speichern'}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
