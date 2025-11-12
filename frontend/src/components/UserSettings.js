import React, { useState } from 'react';
import { User, Key, Save, Shield } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { toast } from 'sonner';
import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

export function UserSettings({ currentUser }) {
  const [oldPassword, setOldPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [changingPassword, setChangingPassword] = useState(false);

  const handlePasswordChange = async (e) => {
    e.preventDefault();
    
    if (newPassword !== confirmPassword) {
      toast.error('Neue Passwörter stimmen nicht überein');
      return;
    }

    if (newPassword.length < 6) {
      toast.error('Neues Passwort muss mindestens 6 Zeichen lang sein');
      return;
    }

    setChangingPassword(true);

    try {
      const token = localStorage.getItem('token');
      await axios.post(`${API}/change-password`, {
        old_password: oldPassword,
        new_password: newPassword
      }, {
        headers: { Authorization: `Bearer ${token}` }
      });

      toast.success('Passwort erfolgreich geändert');
      setOldPassword('');
      setNewPassword('');
      setConfirmPassword('');
    } catch (error) {
      console.error('Password change error:', error);
      toast.error(error.response?.data?.detail || 'Fehler beim Ändern des Passworts');
    } finally {
      setChangingPassword(false);
    }
  };

  const getRoleBadgeColor = (role) => {
    const colors = {
      'owner': 'bg-purple-100 text-purple-800 border-purple-200',
      'admin': 'bg-blue-100 text-blue-800 border-blue-200',
      'buero': 'bg-green-100 text-green-800 border-green-200',
      'handwerker': 'bg-orange-100 text-orange-800 border-orange-200'
    };
    return colors[role] || 'bg-gray-100 text-gray-800 border-gray-200';
  };

  const getRoleDisplayName = (role) => {
    const names = {
      'owner': 'Eigentümer',
      'admin': 'Administrator',
      'buero': 'Büro',
      'handwerker': 'Handwerker'
    };
    return names[role] || role;
  };

  return (
    <div className="user-settings">
      <div className="section-header">
        <div className="section-title">
          <User size={24} />
          <h2>Benutzer-Einstellungen</h2>
        </div>
      </div>

      {/* User Info Card */}
      <Card className="user-info-card">
        <CardHeader>
          <CardTitle>
            <Shield size={20} />
            Meine Kontoinformationen
          </CardTitle>
          <CardDescription>
            Ihre aktuellen Benutzerdaten
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="user-info-grid">
            <div className="info-item">
              <span className="info-label">Benutzername:</span>
              <span className="info-value">{currentUser?.username}</span>
            </div>
            <div className="info-item">
              <span className="info-label">Vollständiger Name:</span>
              <span className="info-value">{currentUser?.full_name || 'Nicht angegeben'}</span>
            </div>
            <div className="info-item">
              <span className="info-label">Rolle:</span>
              <span className={`role-badge ${getRoleBadgeColor(currentUser?.role)}`}>
                {getRoleDisplayName(currentUser?.role)}
              </span>
            </div>
            <div className="info-item">
              <span className="info-label">Status:</span>
              <span className={`status-badge ${currentUser?.is_active ? 'status-active' : 'status-inactive'}`}>
                {currentUser?.is_active ? 'Aktiv' : 'Inaktiv'}
              </span>
            </div>
            {currentUser?.tenant_id && (
              <div className="info-item">
                <span className="info-label">Tenant-ID:</span>
                <span className="info-value tenant-id">{currentUser.tenant_id}</span>
              </div>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Password Change Card */}
      <Card className="password-change-card">
        <CardHeader>
          <CardTitle>
            <Key size={20} />
            Passwort ändern
          </CardTitle>
          <CardDescription>
            Ändern Sie Ihr Passwort für erhöhte Sicherheit
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handlePasswordChange} className="password-form">
            <div className="form-group">
              <Label htmlFor="current-password">Aktuelles Passwort *</Label>
              <Input
                id="current-password"
                type="password"
                value={oldPassword}
                onChange={(e) => setOldPassword(e.target.value)}
                required
                placeholder="Geben Sie Ihr aktuelles Passwort ein"
              />
            </div>
            
            <div className="form-group">
              <Label htmlFor="new-password">Neues Passwort *</Label>
              <Input
                id="new-password"
                type="password"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                required
                placeholder="Mindestens 6 Zeichen"
                minLength="6"
              />
            </div>
            
            <div className="form-group">
              <Label htmlFor="confirm-password">Neues Passwort bestätigen *</Label>
              <Input
                id="confirm-password"
                type="password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                required
                placeholder="Passwort wiederholen"
                minLength="6"
              />
            </div>

            <div className="form-actions">
              <Button 
                type="submit" 
                disabled={changingPassword || !oldPassword || !newPassword || !confirmPassword}
                className="password-submit-btn"
              >
                <Save size={16} />
                {changingPassword ? 'Wird geändert...' : 'Passwort ändern'}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}