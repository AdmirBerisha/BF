import React, { useState, useEffect } from 'react';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Plus, Trash2, Save, Upload } from 'lucide-react';
import { toast } from 'sonner';
import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

export function RapportDialog({ open, onOpenChange, order, onUpdate }) {
  const [reports, setReports] = useState([]);
  const [materials, setMaterials] = useState([]);
  const [loading, setLoading] = useState(false);
  const [extractedMaterials, setExtractedMaterials] = useState([]);
  const [showReviewDialog, setShowReviewDialog] = useState(false);
  const [extracting, setExtracting] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [materialSuggestions, setMaterialSuggestions] = useState([]);
  const [showMaterialSuggestions, setShowMaterialSuggestions] = useState(null); // index of material being edited
  const [internalNotes, setInternalNotes] = useState('');

  useEffect(() => {
    if (order) {
      setReports(order.reports || []);
      setMaterials(order.materials || []);
      setInternalNotes(order.internal_notes || '');
    }
  }, [order]);

  const addReport = () => {
    const newReport = {
      id: `temp-${Date.now()}`,
      date: '',
      time: '',
      work_performed: '',
      hours_spent: '',
      created_at: new Date().toISOString(),
    };
    setReports([...reports, newReport]);
  };

  const updateReport = (index, field, value) => {
    const updated = [...reports];
    updated[index][field] = value;
    setReports(updated);
  };

  const removeReport = (index) => {
    const updated = reports.filter((_, i) => i !== index);
    setReports(updated);
  };

  const addMaterial = () => {
    const newMaterial = {
      id: `temp-${Date.now()}`,
      material: '',
      article_number: '',
      quantity: '',
      unit: '',
      price: '',
    };
    setMaterials([...materials, newMaterial]);
  };

  const updateMaterial = (index, field, value) => {
    const updated = [...materials];
    updated[index][field] = value;
    setMaterials(updated);
  };

  const removeMaterial = (index) => {
    const updated = materials.filter((_, i) => i !== index);


  const searchMaterialPool = async (query, index) => {
    if (!query || query.length < 2) {
      setMaterialSuggestions([]);
      setShowMaterialSuggestions(null);
      return;
    }

    try {
      const token = localStorage.getItem('token');
      const response = await axios.get(`${API}/materials/pool/search?q=${encodeURIComponent(query)}`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setMaterialSuggestions(response.data);
      setShowMaterialSuggestions(index);
    } catch (error) {
      console.error('Error searching material pool:', error);
    }
  };

  const selectMaterialFromPool = (index, materialData) => {
    const updated = [...materials];
    updated[index] = {
      ...updated[index],
      material: materialData.material_name,
      article_number: materialData.article_number,
      price: materialData.price,
      unit: materialData.unit || updated[index].unit
    };
    setMaterials(updated);
    setShowMaterialSuggestions(null);
    setMaterialSuggestions([]);
  };

  const handleMaterialNameChange = (index, value) => {
    updateMaterial(index, 'material', value);
    searchMaterialPool(value, index);
  };

    setMaterials(updated);
  };

  const handleMaterialFileUpload = async (file) => {
    if (!file) return;

    // Check file type
    const fileName = file.name.toLowerCase();
    const validExtensions = ['.pdf', '.eml', '.msg', '.html', '.htm', '.jpg', '.jpeg', '.png', '.heic'];
    const isValid = validExtensions.some(ext => fileName.endsWith(ext));
    
    if (!isValid) {
      toast.error('Ungültiges Dateiformat. Bitte nur PDF, EML, MSG, HTML oder Bilder hochladen.');
      return;
    }

    setExtracting(true);
    try {
      const token = localStorage.getItem('token');
      const formData = new FormData();
      formData.append('file', file);

      const response = await axios.post(`${API}/orders/${order.id}/materials/extract`, formData, {
        headers: {
          Authorization: `Bearer ${token}`,
          'Content-Type': 'multipart/form-data',
        },
      });

      setExtractedMaterials(response.data.materials || []);
      setShowReviewDialog(true);
      toast.success('Materialien extrahiert! Bitte überprüfen Sie die Daten.');
    } catch (error) {
      console.error('Error extracting materials:', error);
      toast.error('Fehler beim Extrahieren der Materialien');
    } finally {
      setExtracting(false);
    }
  };

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleMaterialFileUpload(e.dataTransfer.files[0]);
    }
  };

  const handleFileInputChange = (e) => {
    if (e.target.files && e.target.files[0]) {
      handleMaterialFileUpload(e.target.files[0]);
    }
    e.target.value = ''; // Reset input
  };

  const handleDropzoneClick = () => {
    document.getElementById('material-file-input')?.click();
  };

  const updateExtractedMaterial = (index, field, value) => {
    const updated = [...extractedMaterials];
    updated[index][field] = value;
    setExtractedMaterials(updated);
  };

  const removeExtractedMaterial = (index) => {
    const updated = extractedMaterials.filter((_, i) => i !== index);
    setExtractedMaterials(updated);
  };

  const confirmExtractedMaterials = () => {
    // Add extracted materials to existing materials list
    const materialsToAdd = extractedMaterials.map(mat => ({
      id: `temp-${Date.now()}-${Math.random()}`,
      material: mat.material || '',
      quantity: mat.quantity || '',
      unit: mat.unit || '',
      price: mat.price || '',
    }));
    
    setMaterials([...materials, ...materialsToAdd]);
    setExtractedMaterials([]);
    setShowReviewDialog(false);
    toast.success(`${materialsToAdd.length} Materialien hinzugefügt`);
  };

  const handleSave = async () => {
    setLoading(true);
    try {
      const token = localStorage.getItem('token');
      
      // Get original reports and materials from order to detect deletions
      const originalReportIds = (order.reports || []).map(r => r.id);
      const originalMaterialIds = (order.materials || []).map(m => m.id);
      
      const currentReportIds = reports.map(r => r.id).filter(id => !id.startsWith('temp-'));
      const currentMaterialIds = materials.map(m => m.id).filter(id => !id.startsWith('temp-'));
      
      // Delete removed reports
      const deletedReportIds = originalReportIds.filter(id => !currentReportIds.includes(id));
      for (const reportId of deletedReportIds) {
        await axios.delete(`${API}/orders/${order.id}/reports/${reportId}`, {
          headers: { Authorization: `Bearer ${token}` },
        });
      }
      
      // Delete removed materials
      const deletedMaterialIds = originalMaterialIds.filter(id => !currentMaterialIds.includes(id));
      for (const materialId of deletedMaterialIds) {
        await axios.delete(`${API}/orders/${order.id}/materials/${materialId}`, {
          headers: { Authorization: `Bearer ${token}` },
        });
      }
      
      // Save all reports
      for (const report of reports) {
        const reportData = {
          ...report,
          hours_spent: report.hours_spent ? parseFloat(report.hours_spent) : null,
        };
        
        if (report.id.startsWith('temp-')) {
          await axios.post(`${API}/orders/${order.id}/reports`, reportData, {
            headers: { Authorization: `Bearer ${token}` },
          });
        } else {
          await axios.put(`${API}/orders/${order.id}/reports/${report.id}`, reportData, {
            headers: { Authorization: `Bearer ${token}` },
          });
        }
      }
      
      // Save all materials
      for (const material of materials) {
        const materialData = {
          ...material,
          quantity: material.quantity ? parseFloat(material.quantity) : null,
        };
        
        if (material.id.startsWith('temp-')) {
          await axios.post(`${API}/orders/${order.id}/materials`, materialData, {
            headers: { Authorization: `Bearer ${token}` },
          });
        } else {
          await axios.put(`${API}/orders/${order.id}/materials/${material.id}`, materialData, {
            headers: { Authorization: `Bearer ${token}` },
          });
        }
      }
      
      // Save internal notes
      await axios.patch(
        `${API}/orders/${order.id}/field?field_name=internal_notes&field_value=${encodeURIComponent(internalNotes)}`,
        {},
        { headers: { Authorization: `Bearer ${token}` } }
      );
      
      toast.success('Rapport gespeichert!');
      onUpdate();
      onOpenChange(false);
    } catch (error) {
      console.error('Error saving rapport:', error);
      toast.error('Fehler beim Speichern');
    } finally {
      setLoading(false);
    }
  };

  if (!order) return null;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="rapport-dialog" data-testid="rapport-dialog">
        <DialogHeader>
          <DialogTitle>Rapport bearbeiten - Ref. {order.internal_reference}</DialogTitle>
        </DialogHeader>
        
        <div className="rapport-content">
          {/* Order Context */}
          <div className="order-context">
            <h3>Auftragskontext</h3>
            <div className="context-grid">
              <div><strong>Liegenschaft:</strong> {order.property_name || 'N/A'}</div>
              <div><strong>Objekt:</strong> {order.object_info || 'N/A'}</div>
              <div><strong>Kontakt:</strong> {order.contact_person || 'N/A'}</div>
              <div className="full-width"><strong>Beschreibung:</strong> {order.job_description || 'N/A'}</div>
            </div>
          </div>

          {/* Reports Section */}
          <div className="rapport-section">
            <div className="section-header">
              <h3>Ausführungen</h3>
              <Button size="sm" onClick={addReport} data-testid="add-report-button">
                <Plus size={16} /> Termin hinzufügen
              </Button>
            </div>
            
            {reports.map((report, index) => (
              <div key={report.id} className="report-entry">
                <div className="report-header">
                  <span>Termin {index + 1}</span>
                  <Button variant="ghost" size="sm" onClick={() => removeReport(index)}>
                    <Trash2 size={14} />
                  </Button>
                </div>
                <div className="report-fields">
                  <div className="field-group">
                    <Label>Datum <span className="required-star">*</span></Label>
                    <Input
                      type="date"
                      value={report.date || ''}
                      onChange={(e) => updateReport(index, 'date', e.target.value)}
                      required
                    />
                  </div>
                  <div className="field-group">
                    <Label>Uhrzeit <span className="required-star">*</span></Label>
                    <Input
                      type="time"
                      value={report.time || ''}
                      onChange={(e) => updateReport(index, 'time', e.target.value)}
                      required
                    />
                  </div>
                  <div className="field-group full-width">
                    <Label>Ausgeführte Arbeiten</Label>
                    <Textarea
                      value={report.work_performed || ''}
                      onChange={(e) => updateReport(index, 'work_performed', e.target.value)}
                      rows={3}
                      disabled={!report.date || !report.time}
                      placeholder={!report.date || !report.time ? "Bitte zuerst Datum und Uhrzeit eingeben" : ""}
                    />
                  </div>
                  <div className="field-group">
                    <Label>Stundenaufwand</Label>
                    <Input
                      type="number"
                      step="0.5"
                      value={report.hours_spent || ''}
                      onChange={(e) => updateReport(index, 'hours_spent', e.target.value)}
                      placeholder="z.B. 2.5"
                      disabled={!report.date || !report.time}
                    />
                  </div>
                </div>
              </div>
            ))}
            
            {reports.length === 0 && (
              <div className="empty-message">Noch keine Termine erfasst</div>
            )}
          </div>

          {/* Materials Section */}
          <div className="rapport-section">
            <div className="section-header">
              <h3>Material</h3>
              <Button size="sm" onClick={addMaterial} data-testid="add-material-button">
                <Plus size={16} /> Material hinzufügen
              </Button>
            </div>
            
            {/* Hidden File Input */}
            <input
              type="file"
              id="material-file-input"
              accept=".pdf,.eml,.msg,.html,.htm,.jpg,.jpeg,.png,.heic,image/*"
              style={{ display: 'none' }}
              onChange={handleFileInputChange}
              disabled={extracting}
            />
            
            {/* Drag & Drop Zone for Material List */}
            <div
              className={`material-dropzone ${dragActive ? 'drag-active' : ''} ${extracting ? 'extracting' : ''}`}
              onDragEnter={handleDrag}
              onDragLeave={handleDrag}
              onDragOver={handleDrag}
              onDrop={handleDrop}
              onClick={handleDropzoneClick}
            >
              <Upload className="dropzone-icon" size={32} />
              <p className="dropzone-text">
                {extracting ? 'Extrahiere Materialien...' : 'Materialliste hier ablegen'}
              </p>
              <p className="dropzone-hint">Drag & Drop oder klicken zum Hochladen</p>
              <p className="dropzone-formats">PDF, EML, MSG, HTML oder Bild</p>
            </div>
            
            {/* Material Column Headers */}
            {materials.length > 0 && (
              <div className="material-header">
                <span>Artikelnr.</span>
                <span>Material</span>
                <span>Menge</span>
                <span>Einheit</span>
                <span>Preis/Stk (CHF)</span>
                <span>Total (CHF)</span>
                <span></span>
              </div>
            )}
            
            {materials.map((material, index) => {
              const quantity = parseFloat(material.quantity) || 0;
              const price = parseFloat(material.price) || 0;
              const total = quantity && price ? (quantity * price).toFixed(2) : '';
              
              return (
              <div key={material.id} className="material-entry">
                <Input
                  placeholder="Art.Nr."
                  value={material.article_number || ''}
                  onChange={(e) => updateMaterial(index, 'article_number', e.target.value)}
                />
                <div className="material-autocomplete-wrapper">
                  <Input
                    placeholder="Material"
                    value={material.material || ''}
                    onChange={(e) => handleMaterialNameChange(index, e.target.value)}
                    onBlur={() => setTimeout(() => {
                      if (showMaterialSuggestions === index) {
                        setShowMaterialSuggestions(null);
                      }
                    }, 200)}
                  />
                  {showMaterialSuggestions === index && materialSuggestions.length > 0 && (
                    <div className="material-suggestions-dropdown">
                      {materialSuggestions.map((suggestion) => (
                        <div
                          key={suggestion.id}
                          className="material-suggestion-item"
                          onClick={() => selectMaterialFromPool(index, suggestion)}
                        >
                          <div className="suggestion-name">{suggestion.material_name}</div>
                          <div className="suggestion-details">
                            Art.Nr: {suggestion.article_number} | CHF {parseFloat(suggestion.price).toFixed(2)}
                            {suggestion.unit && ` / ${suggestion.unit}`}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
                <Input
                  type="number"
                  step="0.01"
                  placeholder="Menge"
                  value={material.quantity || ''}
                  onChange={(e) => updateMaterial(index, 'quantity', e.target.value)}
                />
                <Input
                  placeholder="Einheit"
                  value={material.unit || ''}
                  onChange={(e) => updateMaterial(index, 'unit', e.target.value)}
                />
                <Input
                  type="number"
                  step="0.01"
                  placeholder="Preis/Stk"
                  value={material.price || ''}
                  onChange={(e) => updateMaterial(index, 'price', e.target.value)}
                />
                <Input
                  type="text"
                  placeholder="Total"
                  value={total}
                  readOnly
                  className="total-field"
                />
                <Button variant="ghost" size="sm" onClick={() => removeMaterial(index)}>
                  <Trash2 size={14} />
                </Button>
              </div>
              );
            })}
            
            {materials.length === 0 && (
              <div className="empty-message">Kein Material erfasst</div>
            )}
          </div>

          {/* Internal Notes Section */}
          <div className="rapport-section">
            <div className="section-header">
              <h3 className="section-title">📝 Interne Notizen</h3>
              <p className="section-subtitle">Zwischeninformationen für interne Zwecke (nicht für Kunden sichtbar)</p>
            </div>
            <Textarea
              placeholder="Hier interne Notizen eingeben..."
              value={internalNotes}
              onChange={(e) => setInternalNotes(e.target.value)}
              rows={4}
              className="internal-notes-textarea"
            />
          </div>

          {/* Save Button */}
          <div className="dialog-actions">
            <Button onClick={handleSave} disabled={loading} data-testid="save-rapport-button">
              <Save size={16} /> {loading ? 'Speichert...' : 'Speichern'}
            </Button>
          </div>
        </div>
      </DialogContent>

      {/* Review Dialog for Extracted Materials */}
      <Dialog open={showReviewDialog} onOpenChange={setShowReviewDialog}>
        <DialogContent className="rapport-dialog">
          <DialogHeader>
            <DialogTitle>Extrahierte Materialien überprüfen</DialogTitle>
          </DialogHeader>
          
          <div className="rapport-content">
            <p style={{ marginBottom: '1rem', color: '#64748b' }}>
              Bitte überprüfen und korrigieren Sie die extrahierten Daten vor dem Hinzufügen.
            </p>
            
            {/* Column Headers */}
            {extractedMaterials.length > 0 && (
              <div className="material-header">
                <span>Artikelnr.</span>
                <span>Material</span>
                <span>Menge</span>
                <span>Einheit</span>
                <span>Preis/Stk (CHF)</span>
                <span>Total (CHF)</span>
                <span></span>
              </div>
            )}
            
            {extractedMaterials.map((material, index) => {
              const quantity = parseFloat(material.quantity) || 0;
              const price = parseFloat(material.price) || 0;
              const total = quantity && price ? (quantity * price).toFixed(2) : '';
              
              return (
              <div key={index} className="material-entry" style={{ marginBottom: '1rem' }}>
                <Input
                  placeholder="Art.Nr."
                  value={material.article_number || ''}
                  onChange={(e) => updateExtractedMaterial(index, 'article_number', e.target.value)}
                />
                <Input
                  placeholder="Material"
                  value={material.material || ''}
                  onChange={(e) => updateExtractedMaterial(index, 'material', e.target.value)}
                />
                <Input
                  type="number"
                  step="0.01"
                  placeholder="Menge"
                  value={material.quantity || ''}
                  onChange={(e) => updateExtractedMaterial(index, 'quantity', e.target.value)}
                />
                <Input
                  placeholder="Einheit"
                  value={material.unit || ''}
                  onChange={(e) => updateExtractedMaterial(index, 'unit', e.target.value)}
                />
                <Input
                  type="number"
                  step="0.01"
                  placeholder="Preis/Stk"
                  value={material.price || ''}
                  onChange={(e) => updateExtractedMaterial(index, 'price', e.target.value)}
                />
                <Input
                  type="text"
                  placeholder="Total"
                  value={total}
                  readOnly
                  className="total-field"
                />
                <Button variant="ghost" size="sm" onClick={() => removeExtractedMaterial(index)}>
                  <Trash2 size={14} />
                </Button>
              </div>
              );
            })}
            
            {extractedMaterials.length === 0 && (
              <div className="empty-message">Keine Materialien extrahiert</div>
            )}
            
            <div className="dialog-actions" style={{ marginTop: '1.5rem', gap: '0.5rem', display: 'flex' }}>
              <Button variant="outline" onClick={() => setShowReviewDialog(false)}>
                Abbrechen
              </Button>
              <Button onClick={confirmExtractedMaterials} disabled={extractedMaterials.length === 0}>
                <Plus size={16} /> Materialien hinzufügen
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </Dialog>
  );
}
