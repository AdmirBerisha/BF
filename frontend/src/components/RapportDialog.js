import React, { useState, useEffect, useRef } from 'react';
import { Dialog, DialogContent } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Plus, Trash2, Save, Upload, X } from 'lucide-react';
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
  const [showMaterialSuggestions, setShowMaterialSuggestions] = useState(null);
  const [comments, setComments] = useState([]);
  const [newCommentText, setNewCommentText] = useState('');
  const [savingComment, setSavingComment] = useState(false);
  const contentRef = useRef(null);

  useEffect(() => {
    if (order) {
      setReports(order.reports || []);
      setMaterials(order.materials || []);
      fetchComments();
    }
  }, [order]);

  const fetchComments = async () => {
    if (!order) return;
    try {
      const token = localStorage.getItem('token');
      const response = await axios.get(`${API}/orders/${order.id}/comments`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setComments(response.data);
    } catch (error) {
      console.error('Error fetching comments:', error);
    }
  };

  const saveComment = async () => {
    if (!newCommentText.trim()) {
      toast.error('Bitte geben Sie einen Text ein');
      return;
    }

    setSavingComment(true);
    try {
      const token = localStorage.getItem('token');
      await axios.post(
        `${API}/orders/${order.id}/comments`,
        { text: newCommentText },
        { headers: { Authorization: `Bearer ${token}` } }
      );
      setNewCommentText('');
      await fetchComments();
      toast.success('Notiz gespeichert');
    } catch (error) {
      console.error('Error saving comment:', error);
      toast.error('Fehler beim Speichern der Notiz');
    } finally {
      setSavingComment(false);
    }
  };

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
    setMaterials(updated);
  };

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

  const handleMaterialFileUpload = async (file) => {
    if (!file) return;

    const fileName = file.name.toLowerCase();
    const validExtensions = ['.pdf', '.eml', '.msg', '.html', '.htm', '.jpg', '.jpeg', '.png', '.heic', '.xlsx', '.xls'];
    const isValid = validExtensions.some(ext => fileName.endsWith(ext));
    
    if (!isValid) {
      toast.error('Ungültiges Dateiformat. Bitte PDF, Excel, EML, MSG, HTML oder Bilder hochladen.');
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
    e.target.value = '';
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
    const materialsToAdd = extractedMaterials.map(mat => ({
      id: `temp-${Date.now()}-${Math.random()}`,
      material: mat.material || '',
      article_number: mat.article_number || '',
      quantity: mat.quantity || '',
      unit: mat.unit || '',
      price: mat.price || '',
    }));
    
    setMaterials([...materials, ...materialsToAdd]);
    setExtractedMaterials([]);
    setShowReviewDialog(false);
    toast.success(`${materialsToAdd.length} Materialien hinzugefügt`);
  };

  const autoSaveData = async () => {
    try {
      const token = localStorage.getItem('token');
      
      const originalReportIds = (order.reports || []).map(r => r.id);
      const originalMaterialIds = (order.materials || []).map(m => m.id);
      
      const currentReportIds = reports.map(r => r.id).filter(id => !id.startsWith('temp-'));
      const currentMaterialIds = materials.map(m => m.id).filter(id => !id.startsWith('temp-'));
      
      const deletedReportIds = originalReportIds.filter(id => !currentReportIds.includes(id));
      for (const reportId of deletedReportIds) {
        await axios.delete(`${API}/orders/${order.id}/reports/${reportId}`, {
          headers: { Authorization: `Bearer ${token}` },
        });
      }
      
      const deletedMaterialIds = originalMaterialIds.filter(id => !currentMaterialIds.includes(id));
      for (const materialId of deletedMaterialIds) {
        await axios.delete(`${API}/orders/${order.id}/materials/${materialId}`, {
          headers: { Authorization: `Bearer ${token}` },
        });
      }
      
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
      
      for (const material of materials) {
        const materialData = {
          ...material,
          quantity: material.quantity ? parseFloat(material.quantity) : null,
          price: material.price ? parseFloat(material.price) : null,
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
      
      return true;
    } catch (error) {
      console.error('Error auto-saving:', error);
      return false;
    }
  };

  const handleSave = async () => {
    setLoading(true);
    try {
      const success = await autoSaveData();
      if (success) {
        toast.success('Rapport gespeichert!');
        onUpdate();
        onOpenChange(false);
      } else {
        toast.error('Fehler beim Speichern');
      }
    } catch (error) {
      console.error('Error saving rapport:', error);
      toast.error('Fehler beim Speichern');
    } finally {
      setLoading(false);
    }
  };

  const handleClose = async () => {
    await autoSaveData();
    onUpdate();
    onOpenChange(false);
  };

  const calculateTotalCost = () => {
    return materials.reduce((sum, material) => {
      const quantity = parseFloat(material.quantity) || 0;
      const price = parseFloat(material.price) || 0;
      return sum + (quantity * price);
    }, 0).toFixed(2);
  };

  // Generate date parts from date string (YYYY-MM-DD)
  const parseDateString = (dateString) => {
    if (!dateString) return { day: '', month: '', year: '' };
    const [year, month, day] = dateString.split('-');
    return { day, month, year };
  };

  // Generate time parts from time string (HH:MM)
  const parseTimeString = (timeString) => {
    if (!timeString) return { hours: '', minutes: '' };
    const [hours, minutes] = timeString.split(':');
    return { hours, minutes };
  };

  // Combine date parts into YYYY-MM-DD string
  const combineDateParts = (day, month, year) => {
    if (!day || !month || !year) return '';
    return `${year}-${month.padStart(2, '0')}-${day.padStart(2, '0')}`;
  };

  // Combine time parts into HH:MM string
  const combineTimeParts = (hours, minutes) => {
    if (!hours && hours !== '0') return '';
    if (!minutes && minutes !== '0') return '';
    return `${hours.padStart(2, '0')}:${minutes.padStart(2, '0')}`;
  };

  // Generate arrays for dropdowns
  const days = Array.from({length: 31}, (_, i) => i + 1);
  const months = [
    { value: '1', label: 'Januar' },
    { value: '2', label: 'Februar' },
    { value: '3', label: 'März' },
    { value: '4', label: 'April' },
    { value: '5', label: 'Mai' },
    { value: '6', label: 'Juni' },
    { value: '7', label: 'Juli' },
    { value: '8', label: 'August' },
    { value: '9', label: 'September' },
    { value: '10', label: 'Oktober' },
    { value: '11', label: 'November' },
    { value: '12', label: 'Dezember' }
  ];
  const currentYear = new Date().getFullYear();
  const years = Array.from({length: 5}, (_, i) => currentYear - 2 + i);
  const hours = Array.from({length: 24}, (_, i) => i);
  const minutes = [0, 15, 30, 45];

  const formatDateTime = (dateString) => {
    if (!dateString) return '';
    const date = new Date(dateString);
    return date.toLocaleString('de-CH', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  if (!order) return null;

  return (
    <>
      <Dialog open={open} onOpenChange={handleClose}>
        <DialogContent className="rapport-dialog-v2" data-testid="rapport-dialog">
          {/* Custom Sticky Header */}
          <div className="rapport-sticky-header">
            <h2 className="rapport-dialog-title">Rapport bearbeiten - Ref. {order.internal_reference}</h2>
            <button className="rapport-close-btn" onClick={handleClose} type="button">
              <X size={20} />
            </button>
          </div>
          
          <div className="rapport-scrollable-content" ref={contentRef}>
            {/* Order Context */}
            <div className="order-context">
              <h3>Auftragskontext</h3>
              <div className="context-grid">
                <div><strong>Liegenschaft:</strong> {order.property_name || 'N/A'}</div>
                <div><strong>Ort:</strong> {order.location || 'N/A'}</div>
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
                  <Plus size={16} /> Ausführung hinzufügen
                </Button>
              </div>
              
              {reports.map((report, index) => {
                const dateParts = parseDateString(report.date);
                const timeParts = parseTimeString(report.time);
                
                return (
                <div key={report.id} className="report-entry">
                  <div className="report-header">
                    <span>Ausführung {index + 1}</span>
                    <Button variant="ghost" size="sm" onClick={() => removeReport(index)}>
                      <Trash2 size={14} />
                    </Button>
                  </div>
                  <div className="report-fields-improved">
                    {/* Datum - 3 separate Dropdowns */}
                    <div className="field-group full-width">
                      <Label>Datum <span className="required-star">*</span></Label>
                      <div className="date-select-group">
                        <select
                          value={dateParts.day}
                          onChange={(e) => {
                            const newDate = combineDateParts(e.target.value, dateParts.month, dateParts.year);
                            updateReport(index, 'date', newDate);
                          }}
                          className="date-part-select"
                        >
                          <option value="">Tag</option>
                          {days.map(day => (
                            <option key={day} value={day}>{day}</option>
                          ))}
                        </select>
                        <select
                          value={dateParts.month}
                          onChange={(e) => {
                            const newDate = combineDateParts(dateParts.day, e.target.value, dateParts.year);
                            updateReport(index, 'date', newDate);
                          }}
                          className="date-part-select month-select"
                        >
                          <option value="">Monat</option>
                          {months.map(month => (
                            <option key={month.value} value={month.value}>{month.label}</option>
                          ))}
                        </select>
                        <select
                          value={dateParts.year}
                          onChange={(e) => {
                            const newDate = combineDateParts(dateParts.day, dateParts.month, e.target.value);
                            updateReport(index, 'date', newDate);
                          }}
                          className="date-part-select"
                        >
                          <option value="">Jahr</option>
                          {years.map(year => (
                            <option key={year} value={year}>{year}</option>
                          ))}
                        </select>
                      </div>
                    </div>

                    {/* Uhrzeit - 2 separate Dropdowns */}
                    <div className="field-group">
                      <Label>Uhrzeit <span className="required-star">*</span></Label>
                      <div className="time-select-group">
                        <select
                          value={timeParts.hours}
                          onChange={(e) => {
                            const newTime = combineTimeParts(e.target.value, timeParts.minutes);
                            updateReport(index, 'time', newTime);
                          }}
                          className="time-part-select"
                        >
                          <option value="">Std</option>
                          {hours.map(hour => (
                            <option key={hour} value={hour}>{hour.toString().padStart(2, '0')}</option>
                          ))}
                        </select>
                        <span className="time-separator">:</span>
                        <select
                          value={timeParts.minutes}
                          onChange={(e) => {
                            const newTime = combineTimeParts(timeParts.hours, e.target.value);
                            updateReport(index, 'time', newTime);
                          }}
                          className="time-part-select"
                        >
                          <option value="">Min</option>
                          {minutes.map(minute => (
                            <option key={minute} value={minute}>{minute.toString().padStart(2, '0')}</option>
                          ))}
                        </select>
                      </div>
                    </div>

                    {/* Stundenaufwand - Einfaches Number Input */}
                    <div className="field-group">
                      <Label>Stundenaufwand</Label>
                      <Input
                        type="number"
                        step="0.25"
                        min="0"
                        max="24"
                        placeholder="z.B. 2.5"
                        value={report.hours_spent || ''}
                        onChange={(e) => updateReport(index, 'hours_spent', e.target.value)}
                        disabled={!report.date || !report.time}
                        className="hours-input-simple"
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
                        className="mobile-friendly-textarea"
                      />
                    </div>
                  </div>
                </div>
              );
              })}
              
              {reports.length === 0 && (
                <div className="empty-message">Noch keine Ausführungen erfasst</div>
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
              
              <input
                type="file"
                id="material-file-input"
                accept=".pdf,.eml,.msg,.html,.htm,.jpg,.jpeg,.png,.heic,.xlsx,.xls,image/*"
                style={{ display: 'none' }}
                onChange={handleFileInputChange}
                disabled={extracting}
              />
              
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
                <p className="dropzone-formats">PDF, Excel, EML, MSG, HTML oder Bild</p>
              </div>
              
              {materials.length > 0 && (
                <>
                  <div className="material-header">
                    <span>Artikelnr.</span>
                    <span>Material</span>
                    <span>Menge</span>
                    <span>Einheit</span>
                    <span>Preis/Stk (CHF)</span>
                    <span>Total (CHF)</span>
                    <span></span>
                  </div>
                  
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
                  
                  <div className="material-grand-total">
                    <span className="total-label">Gesamtbetrag aller Materialien:</span>
                    <span className="total-value">CHF {calculateTotalCost()}</span>
                  </div>
                </>
              )}
              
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
              
              <div className="comments-log">
                {comments.length === 0 ? (
                  <div className="empty-message">Noch keine Notizen vorhanden</div>
                ) : (
                  comments.map((comment) => (
                    <div key={comment.id} className="comment-item">
                      <div className="comment-header">
                        <span className="comment-user">{comment.username}</span>
                        <span className="comment-time">{formatDateTime(comment.created_at)}</span>
                      </div>
                      <div className="comment-text">{comment.text}</div>
                    </div>
                  ))
                )}
              </div>
              
              <div className="new-comment-input">
                <Textarea
                  placeholder="Neue Notiz eingeben..."
                  value={newCommentText}
                  onChange={(e) => setNewCommentText(e.target.value)}
                  rows={3}
                  className="comment-textarea"
                />
                <Button 
                  onClick={saveComment} 
                  disabled={savingComment || !newCommentText.trim()}
                  size="sm"
                  className="save-comment-button"
                >
                  <Save size={16} /> {savingComment ? 'Speichert...' : 'Speichern'}
                </Button>
              </div>
            </div>

            {/* Save Button */}
            <div className="dialog-actions">
              <Button onClick={handleSave} disabled={loading} data-testid="save-rapport-button">
                <Save size={16} /> {loading ? 'Speichert...' : 'Alles speichern'}
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>

      {/* Review Dialog */}
      <Dialog open={showReviewDialog} onOpenChange={setShowReviewDialog}>
        <DialogContent className="rapport-dialog-v2">
          <div className="rapport-sticky-header">
            <h2 className="rapport-dialog-title">Extrahierte Materialien überprüfen</h2>
            <button className="rapport-close-btn" onClick={() => setShowReviewDialog(false)} type="button">
              <X size={20} />
            </button>
          </div>
          
          <div className="rapport-scrollable-content">
            <p style={{ marginBottom: '1rem', color: '#64748b' }}>
              Bitte überprüfen und korrigieren Sie die extrahierten Daten vor dem Hinzufügen.
            </p>
            
            {extractedMaterials.length > 0 && (
              <>
                <div className="material-header">
                  <span>Artikelnr.</span>
                  <span>Material</span>
                  <span>Menge</span>
                  <span>Einheit</span>
                  <span>Preis/Stk (CHF)</span>
                  <span>Total (CHF)</span>
                  <span></span>
                </div>
                
                {extractedMaterials.map((material, index) => {
                  const quantity = parseFloat(material.quantity) || 0;
                  const price = parseFloat(material.price) || 0;
                  const total = quantity && price ? (quantity * price).toFixed(2) : '';
                  
                  return (
                    <div key={index} className="material-entry">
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
              </>
            )}
            
            <div className="dialog-actions" style={{ marginTop: '1.5rem' }}>
              <Button variant="outline" onClick={() => setShowReviewDialog(false)}>
                Abbrechen
              </Button>
              <Button onClick={confirmExtractedMaterials} disabled={extractedMaterials.length === 0}>
                <Plus size={16} /> {extractedMaterials.length} Materialien hinzufügen
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
}
