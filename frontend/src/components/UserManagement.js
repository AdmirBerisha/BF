import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { Users, Plus, Edit, Trash2, Key, UserCheck, UserX } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { toast } from 'sonner';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

export function UserManagement({ currentUser }) {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showCreateDialog, setShowCreateDialog] = useState(false);
  const [showEditDialog, setShowEditDialog] = useState(false);
  const [showPasswordResetDialog, setShowPasswordResetDialog] = useState(false);
  const [selectedUser, setSelectedUser] = useState(null);
  const [newPassword, setNewPassword] = useState('');
  const [generatedPassword, setGeneratedPassword] = useState('');
  
  const [newUser, setNewUser] = useState({
    username: '',
    password: '',
    role: 'handwerker',
    full_name: '',
    email: ''
  });

  useEffect(() => {
    fetchUsers();
  }, []);

  const fetchUsers = async () => {
    try {
      setLoading(true);
      const token = localStorage.getItem('token');
      const response = await axios.get(`${API}/users`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setUsers(response.data);
    } catch (error) {
      console.error('Error fetching users:', error);
      toast.error('Fehler beim Laden der Benutzer');
    } finally {
      setLoading(false);
    }
  };

  const generatePassword = () => {
    const length = 12;
    const charset = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!@#$%";
    let password = "";
    for (let i = 0; i < length; i++) {
      password += charset.charAt(Math.floor(Math.random() * charset.length));
    }
    return password;
  };

  const handleGeneratePassword = () => {
    const pwd = generatePassword();
    setNewPassword(pwd);
    setGeneratedPassword(pwd);
  };

  const handleResetPassword = async (e) => {
    e.preventDefault();
    
    if (newPassword.length < 6) {
      toast.error('Passwort muss mindestens 6 Zeichen lang sein');
      return;
    }

    try {
      const token = localStorage.getItem('token');
      await axios.post(
        `${API}/users/${selectedUser.id}/reset-password`,
        { new_password: newPassword },
        { headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' } }
      );
      
      toast.success(`Passwort für ${selectedUser.username} zurückgesetzt`);
      setShowPasswordResetDialog(false);
      setNewPassword('');
      setGeneratedPassword('');
      setSelectedUser(null);
    } catch (error) {
      console.error('Error resetting password:', error);
      const errorMsg = error.response?.data?.detail || 'Fehler beim Zurücksetzen des Passworts';
      toast.error(errorMsg);
    }
  };

  const handleCopyPassword = () => {
    navigator.clipboard.writeText(generatedPassword);
    toast.success('Passwort in Zwischenablage kopiert');
  };

  const handleCreateUser = async (e) => {
    e.preventDefault();
    
    // Validate password
    if (newUser.password.length < 6) {
      toast.error('Passwort muss mindestens 6 Zeichen lang sein');
      return;
    }

    try {
      const token = localStorage.getItem('token');
      await axios.post(`${API}/users`, newUser, {
        headers: { Authorization: `Bearer ${token}` }
      });
      
      toast.success('Benutzer erfolgreich erstellt');
      setShowCreateDialog(false);
      setNewUser({
        username: '',
        password: '',
        role: 'handwerker',
        full_name: '',
        email: ''
      });
      fetchUsers();
    } catch (error) {
      console.error('Error creating user:', error);
      const errorMsg = error.response?.data?.detail || 'Fehler beim Erstellen des Benutzers';
      toast.error(errorMsg);
    }
  };

  const handleUpdateUser = async (e) => {
    e.preventDefault();
    try {
      const token = localStorage.getItem('token');
      const updateData = {
        full_name: selectedUser.full_name,
        email: selectedUser.email,
        role: selectedUser.role,
        is_active: selectedUser.is_active
      };
      
      await axios.put(`${API}/users/${selectedUser.id}`, updateData, {
        headers: { Authorization: `Bearer ${token}` }
      });
      
      toast.success('Benutzer erfolgreich aktualisiert');
      setShowEditDialog(false);
      setSelectedUser(null);
      fetchUsers();
    } catch (error) {
      console.error('Error updating user:', error);
      toast.error('Fehler beim Aktualisieren des Benutzers');
    }
  };

  const handleDeactivateUser = async (userId, username) => {
    if (!window.confirm(`Möchten Sie den Benutzer "${username}" wirklich deaktivieren?`)) {
      return;
    }

    try {
      const token = localStorage.getItem('token');
      await axios.delete(`${API}/users/${userId}`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      
      toast.success('Benutzer deaktiviert');
      fetchUsers();
    } catch (error) {
      console.error('Error deactivating user:', error);
      const errorMsg = error.response?.data?.detail || 'Fehler beim Deaktivieren des Benutzers';
      toast.error(errorMsg);
    }
  };

  const getRoleBadge = (role) => {
    const badges = {
      handwerker: 'role-handwerker',
      buero: 'role-buero',
      admin: 'role-admin',
      owner: 'role-owner'
    };
    return badges[role] || 'role-default';
  };

  const getRoleLabel = (role) => {
    const labels = {
      handwerker: 'Handwerker',
      buero: 'Büro',
      admin: 'Administrator',
      owner: 'Owner'
    };
    return labels[role] || role;
  };

  if (loading) {
    return (
      <div className="user-management loading">
        <p>Laden...</p>
      </div>
    );
  }

  return (
    <div className="user-management">
      <div className="section-header">
        <div className="section-title">
          <Users size={24} />
          <h2>Benutzerverwaltung</h2>
        </div>
        <Button onClick={() => setShowCreateDialog(true)}>
          <Plus size={20} />
          Neuer Benutzer
        </Button>
      </div>

      <Card className="users-card">
        <CardHeader>
          <CardTitle>Alle Benutzer ({users.length})</CardTitle>
          <CardDescription>Verwaltung aller Benutzer in Ihrem Tenant</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="users-table">
            <table>
              <thead>
                <tr>
                  <th>Benutzername</th>
                  <th>Vollständiger Name</th>
                  <th>E-Mail</th>
                  <th>Rolle</th>
                  <th>Status</th>
                  <th>Erstellt</th>
                  <th>Aktionen</th>
                </tr>
              </thead>
              <tbody>
                {users.map((user) => (
                  <tr key={user.id} className={!user.is_active ? 'user-inactive' : ''}>
                    <td>
                      <div className="user-username">{user.username}</div>
                    </td>
                    <td>{user.full_name || '-'}</td>
                    <td>{user.email || '-'}</td>
                    <td>
                      <span className={`role-badge ${getRoleBadge(user.role)}`}>
                        {getRoleLabel(user.role)}
                      </span>
                    </td>
                    <td>
                      {user.is_active ? (
                        <span className="status-badge status-active">
                          <UserCheck size={14} />
                          Aktiv
                        </span>
                      ) : (
                        <span className="status-badge status-inactive">
                          <UserX size={14} />
                          Inaktiv
                        </span>
                      )}
                    </td>
                    <td>
                      {user.created_at ? new Date(user.created_at).toLocaleDateString('de-DE') : '-'}
                    </td>
                    <td>
                      <div className="action-buttons">
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => {
                            setSelectedUser(user);
                            setShowEditDialog(true);
                          }}
                          title="Bearbeiten"
                          disabled={user.id === currentUser.id}
                        >
                          <Edit size={16} />
                        </Button>
                        {user.id !== currentUser.id && (
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => {
                              setSelectedUser(user);
                              setNewPassword('');
                              setGeneratedPassword('');
                              setShowPasswordResetDialog(true);
                            }}
                            title="Passwort zurücksetzen"
                          >
                            <Key size={16} />
                          </Button>
                        )}
                        {user.is_active && user.id !== currentUser.id && (
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => handleDeactivateUser(user.id, user.username)}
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

      {/* Create User Dialog */}
      <Dialog open={showCreateDialog} onOpenChange={setShowCreateDialog}>
        <DialogContent className="user-dialog">
          <DialogHeader>
            <DialogTitle>Neuer Benutzer erstellen</DialogTitle>
            <DialogDescription>Erstellen Sie einen neuen Benutzer für Ihr Unternehmen</DialogDescription>
          </DialogHeader>
          <form onSubmit={handleCreateUser} className="user-form">
            <div className="form-row">
              <div className="form-group">
                <Label htmlFor="username">Benutzername *</Label>
                <Input
                  id="username"
                  value={newUser.username}
                  onChange={(e) => setNewUser({ ...newUser, username: e.target.value })}
                  required
                  autoComplete="off"
                />
              </div>
              <div className="form-group">
                <Label htmlFor="password">Passwort *</Label>
                <Input
                  id="password"
                  type="password"
                  value={newUser.password}
                  onChange={(e) => setNewUser({ ...newUser, password: e.target.value })}
                  required
                  autoComplete="new-password"
                  minLength={6}
                />
              </div>
            </div>

            <div className="form-group">
              <Label htmlFor="full_name">Vollständiger Name</Label>
              <Input
                id="full_name"
                value={newUser.full_name}
                onChange={(e) => setNewUser({ ...newUser, full_name: e.target.value })}
              />
            </div>

            <div className="form-group">
              <Label htmlFor="email">E-Mail</Label>
              <Input
                id="email"
                type="email"
                value={newUser.email}
                onChange={(e) => setNewUser({ ...newUser, email: e.target.value })}
              />
            </div>

            <div className="form-group">
              <Label htmlFor="role">Rolle *</Label>
              <select
                id="role"
                value={newUser.role}
                onChange={(e) => setNewUser({ ...newUser, role: e.target.value })}
                className="form-select"
              >
                <option value="handwerker">Handwerker</option>
                <option value="buero">Büro</option>
                <option value="admin">Administrator</option>
              </select>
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

      {/* Edit User Dialog */}
      {selectedUser && (
        <Dialog open={showEditDialog} onOpenChange={setShowEditDialog}>
          <DialogContent className="user-dialog edit-user-dialog">
            <DialogHeader>
              <DialogTitle>Benutzer bearbeiten: {selectedUser.username}</DialogTitle>
              <DialogDescription>Bearbeiten Sie die Benutzer-Informationen und Berechtigungen</DialogDescription>
            </DialogHeader>
            <form onSubmit={handleUpdateUser} className="user-form">
              <div className="form-group">
                <Label>Benutzername (nicht änderbar)</Label>
                <Input value={selectedUser.username} disabled className="disabled-input" />
                <span className="field-hint">Der Benutzername kann nicht geändert werden</span>
              </div>

              <div className="form-row">
                <div className="form-group">
                  <Label htmlFor="edit_full_name">Vollständiger Name</Label>
                  <Input
                    id="edit_full_name"
                    value={selectedUser.full_name || ''}
                    onChange={(e) => setSelectedUser({ ...selectedUser, full_name: e.target.value })}
                    placeholder="z.B. Max Mustermann"
                  />
                </div>

                <div className="form-group">
                  <Label htmlFor="edit_email">E-Mail</Label>
                  <Input
                    id="edit_email"
                    type="email"
                    value={selectedUser.email || ''}
                    onChange={(e) => setSelectedUser({ ...selectedUser, email: e.target.value })}
                    placeholder="max@example.com"
                  />
                </div>
              </div>

              <div className="form-row">
                <div className="form-group">
                  <Label htmlFor="edit_role">Rolle</Label>
                  <select
                    id="edit_role"
                    value={selectedUser.role}
                    onChange={(e) => setSelectedUser({ ...selectedUser, role: e.target.value })}
                    className="form-select"
                  >
                    <option value="handwerker">Handwerker - Kann Aufträge ansehen und bearbeiten</option>
                    <option value="buero">Büro - Kann Aufträge verwalten und Berichte erstellen</option>
                    <option value="admin">Administrator - Volle Berechtigungen inkl. Benutzerverwaltung</option>
                  </select>
                  <span className="field-hint">Legt die Berechtigungen des Benutzers fest</span>
                </div>

                <div className="form-group">
                  <Label htmlFor="edit_is_active">Status</Label>
                  <select
                    id="edit_is_active"
                    value={selectedUser.is_active ? 'active' : 'inactive'}
                    onChange={(e) => setSelectedUser({ ...selectedUser, is_active: e.target.value === 'active' })}
                    className="form-select"
                  >
                    <option value="active">✓ Aktiv - Kann sich anmelden</option>
                    <option value="inactive">✗ Inaktiv - Zugriff gesperrt</option>
                  </select>
                  <span className="field-hint">
                    {selectedUser.is_active ? 'Benutzer kann sich anmelden' : 'Benutzer ist gesperrt'}
                  </span>
                </div>
              </div>

              <div className="info-section">
                <div className="info-item">
                  <span className="info-label">Erstellt am:</span>
                  <span className="info-value">
                    {selectedUser.created_at ? new Date(selectedUser.created_at).toLocaleString('de-DE') : '-'}
                  </span>
                </div>
                <div className="info-item">
                  <span className="info-label">Tenant ID:</span>
                  <span className="info-value">{selectedUser.tenant_id || '-'}</span>
                </div>
              </div>

              <div className="dialog-actions">
                <Button type="button" variant="outline" onClick={() => setShowEditDialog(false)}>
                  Abbrechen
                </Button>
                <Button type="submit">
                  Änderungen speichern
                </Button>
              </div>
            </form>
          </DialogContent>
        </Dialog>
      )}

      {/* Password Reset Dialog */}
      {selectedUser && (
        <Dialog open={showPasswordResetDialog} onOpenChange={setShowPasswordResetDialog}>
          <DialogContent className="password-reset-dialog">
            <DialogHeader>
              <DialogTitle>
                <Key size={20} style={{ display: 'inline', marginRight: '0.5rem' }} />
                Passwort zurücksetzen
              </DialogTitle>
              <DialogDescription>
                Setzen Sie ein neues Passwort für <strong>{selectedUser.username}</strong>
              </DialogDescription>
            </DialogHeader>
            <form onSubmit={handleResetPassword} className="password-reset-form">
              <div className="password-generator-section">
                <Button
                  type="button"
                  variant="outline"
                  onClick={handleGeneratePassword}
                  className="generate-btn"
                >
                  🎲 Sicheres Passwort generieren
                </Button>
                <span className="generator-hint">Empfohlen: Generieren Sie ein starkes Passwort</span>
              </div>

              <div className="form-group">
                <Label htmlFor="new_password">Neues Passwort *</Label>
                <div className="password-input-group">
                  <Input
                    id="new_password"
                    type="text"
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    required
                    minLength={6}
                    placeholder="Mindestens 6 Zeichen"
                    className="password-input"
                  />
                  {generatedPassword && (
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={handleCopyPassword}
                      title="Passwort kopieren"
                      className="copy-password-btn"
                    >
                      <Copy size={16} />
                    </Button>
                  )}
                </div>
                <span className="field-hint">
                  Geben Sie dieses Passwort dem Benutzer. Er kann es nach dem Login ändern.
                </span>
              </div>

              {generatedPassword && (
                <div className="password-display">
                  <div className="password-display-label">Generiertes Passwort:</div>
                  <div className="password-display-value">{generatedPassword}</div>
                  <div className="password-display-hint">
                    ⚠️ Bitte notieren oder kopieren Sie dieses Passwort. Es wird nicht erneut angezeigt.
                  </div>
                </div>
              )}

              <div className="dialog-actions">
                <Button type="button" variant="outline" onClick={() => {
                  setShowPasswordResetDialog(false);
                  setNewPassword('');
                  setGeneratedPassword('');
                }}>
                  Abbrechen
                </Button>
                <Button type="submit" className="reset-btn">
                  Passwort zurücksetzen
                </Button>
              </div>
            </form>
          </DialogContent>
        </Dialog>
      )}
    </div>
  );
}
