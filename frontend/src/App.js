import React, { useState, useEffect } from 'react';
import '@/App.css';
import axios from 'axios';
import { Upload, FileText, Trash2, Copy, CheckCircle, LogOut, Key, User as UserIcon, Users as UsersIcon, FileDown, Printer, Eye, ChevronDown, ChevronUp, Files, Archive, RotateCcw, Edit, Circle, Settings, BarChart3 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog';
import { toast } from 'sonner';
import { RapportDialog } from '@/components/RapportDialog';
import { OwnerDashboard } from '@/components/OwnerDashboard';
import { UserManagement } from '@/components/UserManagement';
import { AuditLog } from '@/components/AuditLog';
import { TenantSettings } from '@/components/TenantSettings';
import { Reports } from '@/components/Reports';
import { OrderFilters } from '@/components/OrderFilters';
import { MobileNavigation } from '@/components/MobileNavigation';
import { MobileFilters } from '@/components/MobileFilters';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

function App() {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [orders, setOrders] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [copiedId, setCopiedId] = useState(null);
  const [showPasswordDialog, setShowPasswordDialog] = useState(false);
  const [oldPassword, setOldPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [currentUser, setCurrentUser] = useState(null);
  const [expandedOrderId, setExpandedOrderId] = useState(null);
  const [currentView, setCurrentView] = useState('active'); // 'active', 'billing', 'invoiced', 'archived'
  const [currentSection, setCurrentSection] = useState('orders'); // 'orders', 'suppliers', 'products', 'customers'
  const [rapportDialogOpen, setRapportDialogOpen] = useState(false);
  const [selectedOrder, setSelectedOrder] = useState(null);
  const [showManualOrderDialog, setShowManualOrderDialog] = useState(false);
  const [manualOrderData, setManualOrderData] = useState({
    client: '',
    property_name: '',
    location: '',
    object_info: '',
    contact_person: '',
    job_description: '',
    billing_address: '',
    total_amount: '',
    order_number: '',
    remarks: ''
  });
  const [customerSuggestions, setCustomerSuggestions] = useState([]);
  const [showCustomerSuggestions, setShowCustomerSuggestions] = useState(false);
  const [suppliers, setSuppliers] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [materialPool, setMaterialPool] = useState([]);
  const [editingField, setEditingField] = useState(null); // {orderId: '', field: '', value: ''}
  const [logoUrl, setLogoUrl] = useState(null);
  const [orderFilters, setOrderFilters] = useState({
    searchText: '',
    status: '',
    client: '',
    property: '',
    dateFrom: '',
    dateTo: ''
  });
  const [filteredOrders, setFilteredOrders] = useState([]);
  const [allOrders, setAllOrders] = useState([]);

  useEffect(() => {
    const token = localStorage.getItem('token');
    if (token) {
      setIsAuthenticated(true);
      fetchCurrentUser();
      
      // Fetch data based on current section
      if (currentSection === 'orders') {
        fetchOrders();
      } else if (currentSection === 'suppliers') {
        fetchSuppliers();
      } else if (currentSection === 'customers') {
        fetchCustomers();
      } else if (currentSection === 'products') {
        fetchMaterialPool();
      }
    }
  }, [currentView, currentSection]);

  const fetchCurrentUser = async () => {
    try {
      const token = localStorage.getItem('token');
      const response = await axios.get(`${API}/users/me`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setCurrentUser(response.data);
      
      // Fetch logo after user is authenticated
      fetchLogo();
      
      // For Handwerker, ensure they see active orders immediately
      if (response.data.role === 'handwerker') {
        setCurrentView('active');
        setCurrentSection('orders');
        // Fetch orders immediately for Handwerker
        fetchOrders();
      }
    } catch (error) {
      console.error('Error fetching current user:', error);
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

  // Listen for logo updates from settings page
  useEffect(() => {
    const handleLogoUpdate = () => {
      fetchLogo();
    };
    window.addEventListener('logoUpdated', handleLogoUpdate);
    return () => {
      window.removeEventListener('logoUpdated', handleLogoUpdate);
    };
  }, []);

  const fetchOrders = async () => {
    try {
      const token = localStorage.getItem('token');
      const response = await axios.get(`${API}/orders`, {
        headers: { Authorization: `Bearer ${token}` },
        params: { archived: currentView === 'archived' }
      });
      
      // Filter orders based on current view
      let filteredOrders = response.data;
      if (currentView === 'active') {
        // Active: not archived and not erledigt and not verrechnet
        filteredOrders = response.data.filter(order => !order.archived && order.status !== 'erledigt' && order.status !== 'verrechnet');
      } else if (currentView === 'billing') {
        // Billing: not archived and status = erledigt
        filteredOrders = response.data.filter(order => !order.archived && order.status === 'erledigt');
      } else if (currentView === 'invoiced') {
        // Invoiced: not archived and status = verrechnet
        filteredOrders = response.data.filter(order => !order.archived && order.status === 'verrechnet');
      }
      // archived view returns already filtered data from backend
      
      setAllOrders(filteredOrders);
      setOrders(filteredOrders);
      setFilteredOrders(filteredOrders);
    } catch (error) {
      console.error('Error fetching orders:', error);
      if (error.response?.status === 401) {
        handleLogout();
      }
      toast.error('Failed to load orders');
    }
  };

  // Apply filters to orders
  const applyFilters = () => {
    let filtered = [...allOrders];

    // Text search
    if (orderFilters.searchText) {
      const searchLower = orderFilters.searchText.toLowerCase();
      filtered = filtered.filter(order =>
        order.internal_reference?.toLowerCase().includes(searchLower) ||
        order.client?.toLowerCase().includes(searchLower) ||
        order.property_name?.toLowerCase().includes(searchLower) ||
        order.location?.toLowerCase().includes(searchLower)
      );
    }

    // Status filter
    if (orderFilters.status) {
      filtered = filtered.filter(order => order.status === orderFilters.status);
    }

    // Client filter
    if (orderFilters.client) {
      filtered = filtered.filter(order => order.client === orderFilters.client);
    }

    // Property filter
    if (orderFilters.property) {
      filtered = filtered.filter(order => order.property_name === orderFilters.property);
    }

    // Date range filter
    if (orderFilters.dateFrom) {
      filtered = filtered.filter(order => order.date >= orderFilters.dateFrom);
    }
    if (orderFilters.dateTo) {
      filtered = filtered.filter(order => order.date <= orderFilters.dateTo);
    }

    setOrders(filtered);
  };

  const resetFilters = () => {
    setOrderFilters({
      searchText: '',
      status: '',
      client: '',
      property: '',
      dateFrom: '',
      dateTo: ''
    });
    setOrders(allOrders);
  };

  // Get unique clients and properties for filter dropdowns
  const getUniqueClients = () => {
    return [...new Set(allOrders.map(o => o.client).filter(Boolean))].sort();
  };

  const getUniqueProperties = () => {
    return [...new Set(allOrders.map(o => o.property_name).filter(Boolean))].sort();
  };

  const fetchSuppliers = async () => {
    try {
      const token = localStorage.getItem('token');
      const response = await axios.get(`${API}/suppliers`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setSuppliers(response.data);
    } catch (error) {
      console.error('Error fetching suppliers:', error);
      if (error.response?.status === 401) {
        handleLogout();
      }
    }
  };

  const fetchCustomers = async () => {
    try {
      const token = localStorage.getItem('token');
      const response = await axios.get(`${API}/customers`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setCustomers(response.data);
    } catch (error) {
      console.error('Error fetching customers:', error);
      if (error.response?.status === 401) {
        handleLogout();
      }
    }
  };

  const fetchMaterialPool = async () => {
    try {
      const token = localStorage.getItem('token');
      const response = await axios.get(`${API}/materials/pool`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setMaterialPool(response.data);
    } catch (error) {
      console.error('Error fetching material pool:', error);
      if (error.response?.status === 401) {
        handleLogout();
      }
    }
  };


  const handleAuth = async (e) => {
    e.preventDefault();
    try {
      const response = await axios.post(`${API}/login`, {
        username,
        password
      });
      
      localStorage.setItem('token', response.data.access_token);
      setIsAuthenticated(true);
      toast.success('Erfolgreich angemeldet!');
      fetchOrders();
      fetchCurrentUser(); // Fetch user data after login
    } catch (error) {
      console.error('Auth error:', error);
      toast.error(error.response?.data?.detail || 'Anmeldung fehlgeschlagen');
    }
  };

  const handleLogout = () => {
    localStorage.removeItem('token');
    setIsAuthenticated(false);
    setCurrentUser(null);
    setOrders([]);
    toast.success('Erfolgreich abgemeldet');
  };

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
    
    try {
      const token = localStorage.getItem('token');
      await axios.post(`${API}/change-password`, {
        old_password: oldPassword,
        new_password: newPassword
      }, {
        headers: { Authorization: `Bearer ${token}` }
      });
      
      toast.success('Passwort erfolgreich geändert');
      setShowPasswordDialog(false);
      setOldPassword('');
      setNewPassword('');
      setConfirmPassword('');
    } catch (error) {
      console.error('Password change error:', error);
      toast.error(error.response?.data?.detail || 'Fehler beim Ändern des Passworts');
    }
  };

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setDragActive(true);
    } else if (e.type === 'dragleave') {
      setDragActive(false);
    }
  };

  const handleDrop = async (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);

    console.log('Drop event received');
    
    // Handle both files and items (for Outlook drag & drop)
    const items = e.dataTransfer.items;
    const files = e.dataTransfer.files;
    
    // Log for debugging
    console.log('DataTransfer items:', items ? items.length : 0);
    console.log('DataTransfer files:', files ? files.length : 0);
    
    // Log all types available for debugging
    if (e.dataTransfer.types) {
      console.log('DataTransfer types:', e.dataTransfer.types);
    }
    
    if (items && items.length > 0) {
      // Iterate through all items to find a valid file
      for (let i = 0; i < items.length; i++) {
        const item = items[i];
        console.log(`Item ${i}: kind="${item.kind}", type="${item.type}"`);
        
        // Try different methods to get the file
        if (item.kind === 'file') {
          const file = item.getAsFile();
          if (file) {
            console.log('File obtained from item.getAsFile():', file.name);
            await uploadFile(file);
            return;
          }
        }
        
        // For Outlook, try getAsFileSystemHandle (modern API)
        if (item.kind === 'file' && typeof item.getAsFileSystemHandle === 'function') {
          try {
            const handle = await item.getAsFileSystemHandle();
            if (handle.kind === 'file') {
              const file = await handle.getFile();
              console.log('File obtained from FileSystemHandle:', file.name);
              await uploadFile(file);
              return;
            }
          } catch (err) {
            console.log('FileSystemHandle failed:', err);
          }
        }
        
        // Try webkitGetAsEntry (older API for directories/files)
        if (typeof item.webkitGetAsEntry === 'function') {
          const entry = item.webkitGetAsEntry();
          if (entry && entry.isFile) {
            entry.file((file) => {
              console.log('File obtained from webkitGetAsEntry:', file.name);
              uploadFile(file);
            });
            return;
          }
        }
        
        // Handle special Outlook formats
        if (item.type && item.type.includes('outlook')) {
          console.log('Outlook specific type detected:', item.type);
          // Try to get as string and process
          item.getAsString((str) => {
            console.log('Outlook string data:', str.substring(0, 100));
          });
        }
      }
    }
    
    // Fallback to files
    if (files && files.length > 0) {
      console.log('Using files fallback:', files[0].name);
      await uploadFile(files[0]);
    } else {
      console.warn('No files found in drop event');
      console.log('Please check browser console for debugging information');
      toast.error('Keine Datei erkannt. Bitte versuchen Sie, die E-Mail zuerst zu speichern und dann die gespeicherte Datei hochzuladen.');
    }
  };

  const handleFileSelect = async (e) => {
    const files = e.target.files;
    if (files && files[0]) {
      await uploadFile(files[0]);
    }
  };

  const uploadFile = async (file) => {
    const fileName = file.name.toLowerCase();
    if (!fileName.endsWith('.pdf') && !fileName.endsWith('.eml') && !fileName.endsWith('.msg')) {
      toast.error('Bitte laden Sie eine PDF-, EML- oder MSG-Datei hoch');
      return;
    }

    setUploading(true);
    const formData = new FormData();
    formData.append('file', file);

    try {
      const token = localStorage.getItem('token');
      await axios.post(`${API}/extract-order`, formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
          'Authorization': `Bearer ${token}`
        },
      });
      toast.success('Auftrag erfolgreich extrahiert!');
      await fetchOrders();
    } catch (error) {
      console.error('Error uploading file:', error);
      if (error.response?.status === 401) {
        handleLogout();
      }
      toast.error(error.response?.data?.detail || 'Fehler beim Extrahieren des Auftrags');
    } finally {
      setUploading(false);
    }
  };

  const deleteOrder = async (orderId) => {
    try {
      const token = localStorage.getItem('token');
      await axios.delete(`${API}/orders/${orderId}`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      toast.success('Auftrag archiviert');
      await fetchOrders();
    } catch (error) {
      console.error('Error deleting order:', error);
      if (error.response?.status === 401) {
        handleLogout();
      }
      toast.error('Fehler beim Archivieren des Auftrags');
    }
  };

  const restoreOrder = async (orderId) => {
    try {
      const token = localStorage.getItem('token');
      const response = await axios.post(`${API}/orders/${orderId}/restore`, {}, {
        headers: { Authorization: `Bearer ${token}` }
      });
      
      const newStatus = response.data.new_status;
      const statusText = {
        'offen': 'Offen',
        'terminiert': 'Terminiert',
        'in_bearbeitung': 'In Bearbeitung'
      }[newStatus] || newStatus;
      
      toast.success(`Auftrag wiederhergestellt (Status: ${statusText})`);
      
      // Switch to active view if not already there
      if (currentView !== 'active') {
        setCurrentView('active');
      }
      
      await fetchOrders();
    } catch (error) {
      console.error('Error restoring order:', error);
      if (error.response?.status === 401) {
        handleLogout();
      }
      toast.error('Fehler beim Wiederherstellen des Auftrags');
    }
  };

  const copyOrderDetails = (order) => {
    const details = `Interne Ref.: ${order.internal_reference}
Empfangsdatum: ${new Date(order.date_received).toLocaleDateString('de-CH')}
Auftraggeber: ${order.client || 'N/A'}
Liegenschaft: ${order.property_name || 'N/A'}
Ort: ${order.location || 'N/A'}
Objekt: ${order.object_info || 'N/A'}
Kontakt: ${order.contact_person || 'N/A'}
Interne Notizen: ${order.internal_notes || 'N/A'}
Auftragsbeschreibung: ${order.job_description || 'N/A'}
Rechnungsadresse: ${order.billing_address || 'N/A'}
Kostendach: ${order.total_amount || 'N/A'}
Externe Auftragsnummer: ${order.order_number || 'N/A'}
Bemerkungen: ${order.remarks || 'N/A'}`;
    
    navigator.clipboard.writeText(details);
    setCopiedId(order.id);
    toast.success('In Zwischenablage kopiert!');
    setTimeout(() => setCopiedId(null), 2000);
  };

  const downloadOrderPDF = async (order) => {
    try {
      const token = localStorage.getItem('token');
      const response = await axios.get(`${API}/orders/${order.id}/pdf`, {
        headers: { Authorization: `Bearer ${token}` },
        responseType: 'blob',
        validateStatus: (status) => status < 500  // Don't throw on 4xx errors
      });
      
      // Check if response is actually a PDF
      if (response.data.type !== 'application/pdf' && response.status !== 200) {
        toast.error('Fehler beim Erstellen des PDFs');
        return;
      }
      
      // Extract filename from Content-Disposition header
      let filename = `Auftrag_${order.internal_reference}.pdf`; // fallback
      const contentDisposition = response.headers['content-disposition'];
      if (contentDisposition) {
        const filenameMatch = contentDisposition.match(/filename=(.+)/);
        if (filenameMatch && filenameMatch[1]) {
          filename = filenameMatch[1].replace(/['"]/g, ''); // Remove quotes
        }
      }
      
      // Create download link
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', filename);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
      
      toast.success('PDF erfolgreich heruntergeladen!');
    } catch (error) {
      console.error('Error downloading PDF:', error);
      if (error.response?.status === 401) {
        handleLogout();
      } else {
        toast.error('Fehler beim Erstellen des PDFs');
      }
    }
  };

  const viewOrderPDF = async (order) => {
    try {
      const token = localStorage.getItem('token');
      const response = await axios.get(`${API}/orders/${order.id}/pdf`, {
        headers: { Authorization: `Bearer ${token}` },
        responseType: 'blob',
        validateStatus: (status) => status < 500
      });
      
      // Check if response is actually a PDF
      if (response.data.type !== 'application/pdf' && response.status !== 200) {
        toast.error('Fehler beim Anzeigen des PDFs');
        return;
      }
      
      // Open PDF in new tab
      const url = window.URL.createObjectURL(new Blob([response.data], { type: 'application/pdf' }));
      window.open(url, '_blank');
      
      toast.success('PDF wird geöffnet...');
    } catch (error) {
      console.error('Error viewing PDF:', error);
      if (error.response?.status === 401) {
        handleLogout();
      } else {
        toast.error('Fehler beim Anzeigen des PDFs');
      }
    }
  };

  const printOrderPDF = async (order) => {
    try {
      const token = localStorage.getItem('token');
      const response = await axios.get(`${API}/orders/${order.id}/pdf`, {
        headers: { Authorization: `Bearer ${token}` },
        responseType: 'blob',
        validateStatus: (status) => status < 500
      });
      
      if (response.data.type !== 'application/pdf' && response.status !== 200) {
        toast.error('Fehler beim Drucken');
        return;
      }
      
      // Open PDF in new window for printing
      const url = window.URL.createObjectURL(new Blob([response.data], { type: 'application/pdf' }));
      const printWindow = window.open(url, '_blank');
      
      // Wait for PDF to load then trigger print
      if (printWindow) {
        printWindow.onload = function() {
          printWindow.print();
        };
      }
      
      toast.success('Druckdialog wird geöffnet...');
    } catch (error) {
      console.error('Error printing PDF:', error);
      if (error.response?.status === 401) {
        handleLogout();
      } else {
        toast.error('Fehler beim Drucken');
      }
    }
  };

  const viewCombinedPDF = async (order) => {
    try {
      const token = localStorage.getItem('token');
      const response = await axios.get(`${API}/orders/${order.id}/combined-pdf`, {
        headers: { Authorization: `Bearer ${token}` },
        responseType: 'blob',
        validateStatus: (status) => status < 500
      });
      
      if (response.data.type !== 'application/pdf' && response.status !== 200) {
        toast.error('Fehler beim Öffnen der Quelldatei');
        return;
      }
      
      // Open combined PDF in new tab
      const url = window.URL.createObjectURL(new Blob([response.data], { type: 'application/pdf' }));
      window.open(url, '_blank');
      
      toast.success('Quelldatei mit Auftrag wird geöffnet...');
    } catch (error) {
      console.error('Error viewing combined PDF:', error);
      if (error.response?.status === 401) {
        handleLogout();
      } else {
        toast.error('Fehler beim Öffnen der Quelldatei');
      }
    }
  };

  const viewOriginalFile = async (order) => {
    try {
      const token = localStorage.getItem('token');
      const response = await axios.get(`${API}/orders/${order.id}/original-file`, {
        headers: { Authorization: `Bearer ${token}` },
        responseType: 'blob',
        validateStatus: (status) => status < 500
      });
      
      if (response.status !== 200) {
        toast.error('Fehler beim Öffnen der ursprünglichen Datei');
        return;
      }
      
      // Determine if it's PDF or EML
      const filename = order.filename || '';
      const contentType = filename.toLowerCase().endsWith('.pdf') ? 'application/pdf' : 'message/rfc822';
      
      // Open original file in new tab
      const url = window.URL.createObjectURL(new Blob([response.data], { type: contentType }));
      window.open(url, '_blank');
      
      toast.success('Ursprüngliche Datei wird geöffnet...');
    } catch (error) {
      console.error('Error viewing original file:', error);
      if (error.response?.status === 401) {
        handleLogout();
      } else {
        toast.error('Fehler beim Öffnen der ursprünglichen Datei');
      }
    }
  };

  const openRapportDialog = (order) => {
    setSelectedOrder(order);
    setRapportDialogOpen(true);
  };

  const handleRapportUpdate = () => {
    fetchOrders();
  };


  const searchCustomers = async (query) => {
    if (!query || query.length < 2) {
      setCustomerSuggestions([]);
      setShowCustomerSuggestions(false);
      return;
    }
    
    try {
      const token = localStorage.getItem('token');
      const response = await axios.get(`${API}/customers/search?q=${encodeURIComponent(query)}`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setCustomerSuggestions(response.data);
      setShowCustomerSuggestions(true);
    } catch (error) {
      console.error('Error searching customers:', error);
    }
  };

  const handleManualOrderSubmit = async (e) => {
    e.preventDefault();
    try {
      const token = localStorage.getItem('token');
      
      // Create order
      await axios.post(`${API}/orders/manual`, {
        ...manualOrderData,
        date_received: new Date().toISOString()
      }, {
        headers: { Authorization: `Bearer ${token}` }
      });
      
      toast.success('Auftrag erfolgreich erstellt!');
      setShowManualOrderDialog(false);
      setManualOrderData({
        client: '',
        property_name: '',
        location: '',
        object_info: '',
        contact_person: '',
        job_description: '',
        billing_address: '',
        total_amount: '',
        order_number: '',
        remarks: ''
      });
      fetchOrders();
    } catch (error) {
      console.error('Error creating manual order:', error);
      toast.error('Fehler beim Erstellen des Auftrags');
    }
  };

  const handleClientInputChange = (value) => {
    setManualOrderData({ ...manualOrderData, client: value });
    searchCustomers(value);
  };

  const selectCustomer = (customerName) => {
    setManualOrderData({ ...manualOrderData, client: customerName });
    setShowCustomerSuggestions(false);
    setCustomerSuggestions([]);
  };


  const startEditingField = (orderId, fieldName, currentValue) => {
    setEditingField({ orderId, field: fieldName, value: currentValue || '' });
  };

  const cancelEditingField = () => {
    setEditingField(null);
  };

  const saveFieldEdit = async () => {
    if (!editingField) return;
    
    try {
      const token = localStorage.getItem('token');
      await axios.patch(
        `${API}/orders/${editingField.orderId}/field?field_name=${editingField.field}&field_value=${encodeURIComponent(editingField.value)}`,
        {},
        { headers: { Authorization: `Bearer ${token}` } }
      );
      toast.success('Feld aktualisiert!');
      setEditingField(null);
      fetchOrders();
    } catch (error) {
      console.error('Error updating field:', error);
      toast.error('Fehler beim Aktualisieren des Feldes');
    }
  };


  const updateOrderStatus = async (orderId, newStatus) => {
    try {
      const token = localStorage.getItem('token');
      await axios.put(`${API}/orders/${orderId}/status?status=${newStatus}`, {}, {
        headers: { Authorization: `Bearer ${token}` }
      });
      toast.success('Status aktualisiert!');
      await fetchOrders();
    } catch (error) {
      console.error('Error updating status:', error);
      if (error.response?.status === 401) {
        handleLogout();
      }
      toast.error('Fehler beim Aktualisieren des Status');
    }
  };

  const getStatusInfo = (status, isArchived = false) => {
    // If archived, show black icon
    if (isArchived) {
      return { label: 'Archiviert', color: 'status-archived', icon: '⚫' };
    }
    
    const statusMap = {
      'offen': { label: 'Offen', color: 'status-offen', icon: '🔴' },
      'terminiert': { label: 'Terminiert', color: 'status-terminiert', icon: '🟠' },
      'in_bearbeitung': { label: 'In Bearbeitung', color: 'status-in-bearbeitung', icon: '🟡' },
      'erledigt': { label: 'Erledigt', color: 'status-erledigt', icon: '🟢' },
      'verrechnet': { label: 'Verrechnet', color: 'status-verrechnet', icon: '🔵' }
    };
    return statusMap[status] || statusMap['offen'];
  };

  const formatDate = (dateString) => {
    return new Date(dateString).toLocaleDateString('de-CH', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit'
    });
  };

  if (!isAuthenticated) {
    return (
      <div className="login-container">
        <Card className="login-card" data-testid="login-card">
          <CardHeader>
            <div className="login-header">
              <FileText className="login-icon" size={40} />
              <CardTitle className="login-title">Craftman</CardTitle>
            </div>
            <CardDescription>
              Anmelden, um auf Ihre Aufträge zuzugreifen
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleAuth} className="login-form">
              <div className="form-group">
                <Label htmlFor="username">Benutzername</Label>
                <Input
                  id="username"
                  data-testid="username-input"
                  type="text"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  required
                  placeholder="Geben Sie Ihren Benutzernamen ein"
                />
              </div>
              <div className="form-group">
                <Label htmlFor="password">Passwort</Label>
                <Input
                  id="password"
                  data-testid="password-input"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  placeholder="Geben Sie Ihr Passwort ein"
                />
              </div>
              <Button
                data-testid="auth-submit-button"
                type="submit"
                className="auth-button"
              >
                Anmelden
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>
    );
  }

  // Check if current user is owner
  const isOwner = currentUser?.is_owner === true;

  // If owner, show Owner Dashboard
  if (isOwner) {
    return (
      <div className="app-container">
        <div className="content-wrapper">
          <header className="header">
            <div className="header-content">
              <div className="logo-section">
                {logoUrl ? (
                  <img src={logoUrl} alt="Firmen-Logo" className="tenant-logo" />
                ) : (
                  <FileText className="logo-icon" size={32} />
                )}
                <h1 className="title">Craftman - Owner Portal</h1>
              </div>
              <p className="subtitle">Plattform-Verwaltung und Tenant-Management</p>
            </div>
            <div className="header-actions">
              <div className="user-info">
                <UserIcon size={16} />
                <span>{currentUser?.username} (Owner)</span>
              </div>
              <Dialog open={showPasswordDialog} onOpenChange={setShowPasswordDialog}>
                <DialogTrigger asChild>
                  <Button variant="outline" size="sm" className="action-btn">
                    <Key size={16} />
                    Passwort ändern
                  </Button>
                </DialogTrigger>
                <DialogContent>
                  <DialogHeader>
                    <DialogTitle>Passwort ändern</DialogTitle>
                    <DialogDescription>Ändern Sie Ihr Passwort</DialogDescription>
                  </DialogHeader>
                  <form onSubmit={handlePasswordChange} className="password-form">
                    <div className="form-group">
                      <Label htmlFor="old-password">Altes Passwort</Label>
                      <Input
                        id="old-password"
                        data-testid="old-password-input"
                        type="password"
                        value={oldPassword}
                        onChange={(e) => setOldPassword(e.target.value)}
                        required
                      />
                    </div>
                    <div className="form-group">
                      <Label htmlFor="new-password">Neues Passwort</Label>
                      <Input
                        id="new-password"
                        data-testid="new-password-input"
                        type="password"
                        value={newPassword}
                        onChange={(e) => setNewPassword(e.target.value)}
                        required
                      />
                    </div>
                    <div className="form-group">
                      <Label htmlFor="confirm-password">Neues Passwort bestätigen</Label>
                      <Input
                        id="confirm-password"
                        data-testid="confirm-password-input"
                        type="password"
                        value={confirmPassword}
                        onChange={(e) => setConfirmPassword(e.target.value)}
                        required
                      />
                    </div>
                    <Button data-testid="submit-password-change" type="submit" className="submit-btn">
                      Passwort ändern
                    </Button>
                  </form>
                </DialogContent>
              </Dialog>
              <Button data-testid="logout-button" variant="outline" size="sm" onClick={handleLogout} className="action-btn">
                <LogOut size={16} />
                Abmelden
              </Button>
            </div>
          </header>

          <main className="main-content owner-main">
            <OwnerDashboard />
          </main>
        </div>
      </div>
    );
  }

  // Regular user view
  return (
    <div className="app-container">
      <div className="content-wrapper">
        <header className="header">
          <div className="header-content">
            <div className="logo-section">
              {logoUrl ? (
                <img src={logoUrl} alt="Firmen-Logo" className="tenant-logo" />
              ) : (
                <FileText className="logo-icon" size={32} />
              )}
              <h1 className="title">Craftman</h1>
            </div>
            <p className="subtitle">Verwalten Sie Ihre Aufträge, Rapporte und Abrechnungen effizient</p>
          </div>
          <div className="header-actions">
            {/* Mobile Navigation */}
            <div className="mobile-nav-wrapper">
              <MobileNavigation 
                currentUser={currentUser}
                currentSection={currentSection}
                setCurrentSection={setCurrentSection}
              />
            </div>
            
            {/* Desktop Header Actions */}
            <div className="desktop-header-actions">
              <div className="user-info">
                <UserIcon size={16} />
                <span>{currentUser?.username || currentUser}</span>
              </div>
              <Button 
                data-testid="toggle-active-button" 
                variant={currentView === 'active' ? "default" : "outline"} 
                size="sm" 
                onClick={() => setCurrentView('active')} 
                className="action-btn"
              >
                <FileText size={16} />
                Aktiv
              </Button>
            {currentUser?.role !== 'handwerker' && (
              <>
                <Button 
                  data-testid="toggle-billing-button" 
                  variant={currentView === 'billing' ? "default" : "outline"} 
                  size="sm" 
                  onClick={() => setCurrentView('billing')} 
                  className="action-btn"
                >
                  <Archive size={16} />
                  Abrechnen
                </Button>
                <Button 
                  data-testid="toggle-invoiced-button" 
                  variant={currentView === 'invoiced' ? "default" : "outline"} 
                  size="sm" 
                  onClick={() => setCurrentView('invoiced')} 
                  className="action-btn"
                >
                  <Archive size={16} />
                  Verrechnet
                </Button>
                <Button 
                  data-testid="toggle-archive-button" 
                  variant={currentView === 'archived' ? "default" : "outline"} 
                  size="sm" 
                  onClick={() => setCurrentView('archived')} 
                  className="action-btn"
                >
                  <Archive size={16} />
                  Archiv
                </Button>
              </>
            )}
            <Dialog open={showPasswordDialog} onOpenChange={setShowPasswordDialog}>
              <DialogTrigger asChild>
                <Button data-testid="change-password-button" variant="outline" size="sm" className="action-btn">
                  <Key size={16} />
                  Passwort ändern
                </Button>
              </DialogTrigger>
              <DialogContent data-testid="password-dialog">
                <DialogHeader>
                  <DialogTitle>Passwort ändern</DialogTitle>
                  <DialogDescription>
                    Geben Sie Ihr aktuelles Passwort ein und wählen Sie ein neues
                  </DialogDescription>
                </DialogHeader>
                <form onSubmit={handlePasswordChange} className="password-form">
                  <div className="form-group">
                    <Label htmlFor="old-password">Aktuelles Passwort</Label>
                    <Input
                      id="old-password"
                      data-testid="old-password-input"
                      type="password"
                      value={oldPassword}
                      onChange={(e) => setOldPassword(e.target.value)}
                      required
                    />
                  </div>
                  <div className="form-group">
                    <Label htmlFor="new-password">Neues Passwort</Label>
                    <Input
                      id="new-password"
                      data-testid="new-password-input"
                      type="password"
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      required
                    />
                  </div>
                  <div className="form-group">
                    <Label htmlFor="confirm-password">Neues Passwort bestätigen</Label>
                    <Input
                      id="confirm-password"
                      data-testid="confirm-password-input"
                      type="password"
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      required
                    />
                  </div>
                  <Button data-testid="submit-password-change" type="submit" className="submit-btn">
                    Passwort ändern
                  </Button>
                </form>
              </DialogContent>
            </Dialog>
            <Button data-testid="logout-button" variant="outline" size="sm" onClick={handleLogout} className="action-btn">
              <LogOut size={16} />
              Abmelden
            </Button>
            </div>
          </div>
        </header>

        <div className="main-layout">
          {/* Sidebar Navigation - Desktop */}
          <aside className="sidebar desktop-sidebar">
            <nav className="sidebar-nav">
              <Button
                variant={currentSection === 'orders' ? 'default' : 'ghost'}
                className="sidebar-btn"
                onClick={() => setCurrentSection('orders')}
              >
                <FileText size={20} />
                <span>Aufträge</span>
              </Button>
              <Button
                variant={currentSection === 'suppliers' ? 'default' : 'ghost'}
                className="sidebar-btn"
                onClick={() => setCurrentSection('suppliers')}
              >
                <Files size={20} />
                <span>Lieferanten</span>
              </Button>
              <Button
                variant={currentSection === 'products' ? 'default' : 'ghost'}
                className="sidebar-btn"
                onClick={() => setCurrentSection('products')}
              >
                <Archive size={20} />
                <span>Produkte</span>
              </Button>
              <Button
                variant={currentSection === 'customers' ? 'default' : 'ghost'}
                className="sidebar-btn"
                onClick={() => setCurrentSection('customers')}
              >
                <UserIcon size={20} />
                <span>Kunden</span>
              </Button>
              {currentUser?.role === 'admin' && (
                <>
                  <Button
                    variant={currentSection === 'users' ? 'default' : 'ghost'}
                    className="sidebar-btn"
                    onClick={() => setCurrentSection('users')}
                  >
                    <UsersIcon size={20} />
                    <span>Benutzer</span>
                  </Button>
                  <Button
                    variant={currentSection === 'audit' ? 'default' : 'ghost'}
                    className="sidebar-btn"
                    onClick={() => setCurrentSection('audit')}
                  >
                    <FileText size={20} />
                    <span>Audit-Log</span>
                  </Button>
                  <Button
                    variant={currentSection === 'settings' ? 'default' : 'ghost'}
                    className="sidebar-btn"
                    onClick={() => setCurrentSection('settings')}
                  >
                    <Settings size={20} />
                    <span>Einstellungen</span>
                  </Button>
                  <Button
                    variant={currentSection === 'reports' ? 'default' : 'ghost'}
                    className="sidebar-btn"
                    onClick={() => setCurrentSection('reports')}
                  >
                    <BarChart3 size={20} />
                    <span>Reports</span>
                  </Button>
                </>
              )}
            </nav>
          </aside>

          <main className="main-content">
            {/* Orders Section */}
            {currentSection === 'orders' && (
              <>
                <Card className="upload-card" data-testid="upload-card">
                  <CardHeader>
                    <CardTitle>Auftragsdokument hochladen</CardTitle>
                    <CardDescription>Ziehen Sie Ihre PDF-, EML- oder MSG-Datei per Drag & Drop oder klicken Sie zum Durchsuchen</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <div
                      data-testid="dropzone"
                      className={`dropzone ${dragActive ? 'drag-active' : ''} ${uploading ? 'uploading' : ''}`}
                      onDragEnter={handleDrag}
                      onDragLeave={handleDrag}
                      onDragOver={handleDrag}
                      onDrop={handleDrop}
                      onClick={() => document.getElementById('fileInput').click()}
                    >
                      <input
                        id="fileInput"
                        data-testid="file-input"
                        type="file"
                        accept=".pdf,.eml,.msg"
                        onChange={handleFileSelect}
                        style={{ display: 'none' }}
                      />
                      <Upload className="upload-icon" size={48} />
                      <p className="dropzone-text">
                        {uploading ? 'Auftragsinformationen werden extrahiert...' : 'PDF-, EML- oder MSG-Datei hier ablegen oder zum Durchsuchen klicken'}
                      </p>
                      <p className="dropzone-hint">PDF-, EML- und MSG-Dateien werden unterstützt</p>
                    </div>
                  </CardContent>
                </Card>

                <div className="manual-order-section">
                  <Button
                    onClick={() => setShowManualOrderDialog(true)}
                    variant="outline"
                    size="lg"
                    className="manual-order-btn"
                  >
                    <FileText size={20} />
                    Auftrag manuell erstellen
                  </Button>
                </div>

          {/* Order Filters - Desktop */}
          <div className="desktop-filters">
            <OrderFilters
              filters={orderFilters}
              onFiltersChange={setOrderFilters}
              onSearch={applyFilters}
              onReset={resetFilters}
              currentView={currentView}
              availableClients={getUniqueClients()}
              availableProperties={getUniqueProperties()}
              totalCount={orders.length}
            />
          </div>

          {/* Order Filters - Mobile */}
          <div className="mobile-filters-container">
            <MobileFilters
              filters={orderFilters}
              onFiltersChange={setOrderFilters}
              onSearch={applyFilters}
              onReset={resetFilters}
              currentView={currentView}
              availableClients={getUniqueClients()}
              availableProperties={getUniqueProperties()}
              totalCount={orders.length}
            />
          </div>

          <Card className="orders-card" data-testid="orders-card">
            <CardHeader>
              <CardTitle>Auftragsübersicht ({orders.length})</CardTitle>
              <CardDescription>Verwalten Sie Ihre Aufträge, Rapporte und Abrechnungen</CardDescription>
            </CardHeader>
            <CardContent>
              {orders.length === 0 ? (
                <div className="empty-state" data-testid="empty-state">
                  <FileText size={64} className="empty-icon" />
                  <p className="empty-text">Noch keine Aufträge extrahiert</p>
                  <p className="empty-hint">Laden Sie eine PDF- oder EML-Datei hoch, um zu beginnen</p>
                </div>
              ) : (
                <div className="orders-list">
                  {orders.map((order) => (
                    <div key={order.id} className="order-item" data-testid={`order-item-${order.id}`}>
                      <div 
                        className="order-summary"
                        data-testid={`order-summary-${order.id}`}
                      >
                        <div className="order-summary-content">
                          <div className="status-icon-column">
                            <span className="status-icon" data-testid={`status-icon-${order.id}`}>
                              {getStatusInfo(order.status, order.archived).icon}
                            </span>
                          </div>
                          <div className="order-summary-field">
                            <span className="field-label">Ref.:</span>
                            <strong data-testid="internal-reference">{order.internal_reference}</strong>
                          </div>
                          <div className="order-summary-field">
                            <span className="field-label">Datum:</span>
                            <span data-testid="date-received">{formatDate(order.date_received)}</span>
                          </div>
                          <div className="order-summary-field order-summary-flex">
                            <span className="field-label">Liegenschaft:</span>
                            <span data-testid="property-name">{order.property_name || 'N/A'}</span>
                          </div>
                          <div className="order-summary-field order-summary-flex">
                            <span className="field-label">Auftraggeber:</span>
                            <span data-testid="client">{order.client || 'N/A'}</span>
                          </div>
                          <div className="order-summary-field">
                            <span className="field-label">Aktionen:</span>
                          </div>
                          <div className="order-summary-buttons">
                            <Button
                              data-testid={`copy-button-${order.id}`}
                              variant="ghost"
                              size="sm"
                              onClick={(e) => {
                                e.stopPropagation();
                                copyOrderDetails(order);
                              }}
                              className="action-button-compact"
                              title="In Zwischenablage kopieren"
                            >
                              {copiedId === order.id ? (
                                <CheckCircle size={16} className="text-green-500" />
                              ) : (
                                <Copy size={16} />
                              )}
                            </Button>
                            <Button
                              data-testid={`source-button-${order.id}`}
                              variant="ghost"
                              size="sm"
                              onClick={(e) => {
                                e.stopPropagation();
                                viewCombinedPDF(order);
                              }}
                              className="action-button-compact source-button"
                              title="Quelldatei mit Auftrag ansehen"
                            >
                              <Files size={16} />
                            </Button>
                            <Button
                              data-testid={`view-button-${order.id}`}
                              variant="ghost"
                              size="sm"
                              onClick={(e) => {
                                e.stopPropagation();
                                viewOrderPDF(order);
                              }}
                              className="action-button-compact"
                              title="PDF ansehen"
                            >
                              <Eye size={16} />
                            </Button>
                            <Button
                              data-testid={`pdf-button-${order.id}`}
                              variant="ghost"
                              size="sm"
                              onClick={(e) => {
                                e.stopPropagation();
                                downloadOrderPDF(order);
                              }}
                              className="action-button-compact"
                              title="PDF herunterladen"
                            >
                              <FileDown size={16} />
                            </Button>
                            <Button
                              data-testid={`print-button-${order.id}`}
                              variant="ghost"
                              size="sm"
                              onClick={(e) => {
                                e.stopPropagation();
                                printOrderPDF(order);
                              }}
                              className="action-button-compact"
                              title="Drucken"
                            >
                              <Printer size={16} />
                            </Button>
                            <Button
                              data-testid={`delete-button-${order.id}`}
                              variant="ghost"
                              size="sm"
                              onClick={(e) => {
                                e.stopPropagation();
                                currentView === 'archived' ? restoreOrder(order.id) : deleteOrder(order.id);
                              }}
                              className={`action-button-compact ${currentView === 'archived' ? 'restore-button' : 'delete-button'}`}
                              title={currentView === 'archived' ? "Auftrag wiederherstellen" : "Auftrag archivieren"}
                            >
                              {currentView === 'archived' ? <RotateCcw size={16} /> : <Trash2 size={16} />}
                            </Button>
                          </div>
                          <div 
                            className="order-summary-toggle"
                            onClick={() => setExpandedOrderId(expandedOrderId === order.id ? null : order.id)}
                          >
                            {expandedOrderId === order.id ? (
                              <ChevronUp size={20} className="chevron-icon" />
                            ) : (
                              <ChevronDown size={20} className="chevron-icon" />
                            )}
                          </div>
                        </div>
                      </div>
                      
                      {expandedOrderId === order.id && (
                        <div className="order-details" data-testid={`order-details-${order.id}`}>
                          <div className="details-header">
                            <h3 className="details-title">Vollständige Auftragsdetails</h3>
                          </div>
                          
                          <div className="details-grid">
                            <div className="detail-item">
                              <span className="detail-label">Interne Referenz</span>
                              <span className="detail-value" data-testid="internal-reference-detail">{order.internal_reference}</span>
                            </div>
                            <div className="detail-item">
                              <span className="detail-label">Empfangsdatum</span>
                              <span className="detail-value" data-testid="date-received-detail">{formatDate(order.date_received)}</span>
                            </div>
                            <div className="detail-item">
                              <span className="detail-label">Externe Auftragsnummer</span>
                              {editingField?.orderId === order.id && editingField?.field === 'order_number' ? (
                                <div className="field-edit-wrapper">
                                  <Input
                                    value={editingField.value}
                                    onChange={(e) => setEditingField({...editingField, value: e.target.value})}
                                    className="field-edit-input"
                                  />
                                  <div className="field-edit-actions">
                                    <Button size="sm" variant="ghost" onClick={cancelEditingField} className="field-cancel-btn">
                                      Abbrechen
                                    </Button>
                                    <Button size="sm" onClick={saveFieldEdit} className="field-save-btn">
                                      <CheckCircle size={14} />
                                      Speichern
                                    </Button>
                                  </div>
                                </div>
                              ) : (
                                <div className="detail-value-with-edit">
                                  <span className="detail-value" data-testid="order-number">{order.order_number || 'N/A'}</span>
                                  {order.status !== 'verrechnet' && (
                                    <Edit
                                      size={14}
                                      className="field-edit-icon"
                                      onClick={() => startEditingField(order.id, 'order_number', order.order_number)}
                                    />
                                  )}
                                </div>
                              )}
                            </div>
                            <div className="detail-item">
                              <span className="detail-label">Auftraggeber</span>
                              {editingField?.orderId === order.id && editingField?.field === 'client' ? (
                                <div className="field-edit-wrapper">
                                  <Input
                                    value={editingField.value}
                                    onChange={(e) => setEditingField({...editingField, value: e.target.value})}
                                    className="field-edit-input"
                                  />
                                  <div className="field-edit-actions">
                                    <Button size="sm" variant="ghost" onClick={cancelEditingField} className="field-cancel-btn">
                                      Abbrechen
                                    </Button>
                                    <Button size="sm" onClick={saveFieldEdit} className="field-save-btn">
                                      <CheckCircle size={14} />
                                      Speichern
                                    </Button>
                                  </div>
                                </div>
                              ) : (
                                <div className="detail-value-with-edit">
                                  <span className="detail-value" data-testid="client-detail">{order.client || 'N/A'}</span>
                                  {order.status !== 'verrechnet' && (
                                    <Edit
                                      size={14}
                                      className="field-edit-icon"
                                      onClick={() => startEditingField(order.id, 'client', order.client)}
                                    />
                                  )}
                                </div>
                              )}
                            </div>
                            <div className="detail-item">
                              <span className="detail-label">Liegenschaft</span>
                              {editingField?.orderId === order.id && editingField?.field === 'property_name' ? (
                                <div className="field-edit-wrapper">
                                  <Input
                                    value={editingField.value}
                                    onChange={(e) => setEditingField({...editingField, value: e.target.value})}
                                    className="field-edit-input"
                                  />
                                  <div className="field-edit-actions">
                                    <Button size="sm" variant="ghost" onClick={cancelEditingField} className="field-cancel-btn">
                                      Abbrechen
                                    </Button>
                                    <Button size="sm" onClick={saveFieldEdit} className="field-save-btn">
                                      <CheckCircle size={14} />
                                      Speichern
                                    </Button>
                                  </div>
                                </div>
                              ) : (
                                <div className="detail-value-with-edit">
                                  <span className="detail-value" data-testid="property-name-detail">{order.property_name || 'N/A'}</span>
                                  {order.status !== 'verrechnet' && (
                                    <Edit
                                      size={14}
                                      className="field-edit-icon"
                                      onClick={() => startEditingField(order.id, 'property_name', order.property_name)}
                                    />
                                  )}
                                </div>
                              )}
                            </div>
                            <div className="detail-item">
                              <span className="detail-label">Ort</span>
                              {editingField?.orderId === order.id && editingField?.field === 'location' ? (
                                <div className="field-edit-wrapper">
                                  <Input
                                    value={editingField.value}
                                    onChange={(e) => setEditingField({...editingField, value: e.target.value})}
                                    className="field-edit-input"
                                  />
                                  <div className="field-edit-actions">
                                    <Button size="sm" variant="ghost" onClick={cancelEditingField} className="field-cancel-btn">
                                      Abbrechen
                                    </Button>
                                    <Button size="sm" onClick={saveFieldEdit} className="field-save-btn">
                                      <CheckCircle size={14} />
                                      Speichern
                                    </Button>
                                  </div>
                                </div>
                              ) : (
                                <div className="detail-value-with-edit">
                                  <span className="detail-value" data-testid="location">{order.location || 'N/A'}</span>
                                  {order.status !== 'verrechnet' && (
                                    <Edit
                                      size={14}
                                      className="field-edit-icon"
                                      onClick={() => startEditingField(order.id, 'location', order.location)}
                                    />
                                  )}
                                </div>
                              )}
                            </div>
                            <div className="detail-item">
                              <span className="detail-label">Objekt</span>
                              {editingField?.orderId === order.id && editingField?.field === 'object_info' ? (
                                <div className="field-edit-wrapper">
                                  <Input
                                    value={editingField.value}
                                    onChange={(e) => setEditingField({...editingField, value: e.target.value})}
                                    className="field-edit-input"
                                  />
                                  <div className="field-edit-actions">
                                    <Button size="sm" variant="ghost" onClick={cancelEditingField} className="field-cancel-btn">
                                      Abbrechen
                                    </Button>
                                    <Button size="sm" onClick={saveFieldEdit} className="field-save-btn">
                                      <CheckCircle size={14} />
                                      Speichern
                                    </Button>
                                  </div>
                                </div>
                              ) : (
                                <div className="detail-value-with-edit">
                                  <span className="detail-value" data-testid="object-info">{order.object_info || 'N/A'}</span>
                                  {order.status !== 'verrechnet' && (
                                    <Edit
                                      size={14}
                                      className="field-edit-icon"
                                      onClick={() => startEditingField(order.id, 'object_info', order.object_info)}
                                    />
                                  )}
                                </div>
                              )}
                            </div>
                            <div className="detail-item">
                              <span className="detail-label">Kontaktperson</span>
                              {editingField?.orderId === order.id && editingField?.field === 'contact_person' ? (
                                <div className="field-edit-wrapper">
                                  <Input
                                    value={editingField.value}
                                    onChange={(e) => setEditingField({...editingField, value: e.target.value})}
                                    className="field-edit-input"
                                  />
                                  <div className="field-edit-actions">
                                    <Button size="sm" variant="ghost" onClick={cancelEditingField} className="field-cancel-btn">
                                      Abbrechen
                                    </Button>
                                    <Button size="sm" onClick={saveFieldEdit} className="field-save-btn">
                                      <CheckCircle size={14} />
                                      Speichern
                                    </Button>
                                  </div>
                                </div>
                              ) : (
                                <div className="detail-value-with-edit">
                                  <span className="detail-value" data-testid="contact-person">{order.contact_person || 'N/A'}</span>
                                  {order.status !== 'verrechnet' && (
                                    <Edit
                                      size={14}
                                      className="field-edit-icon"
                                      onClick={() => startEditingField(order.id, 'contact_person', order.contact_person)}
                                    />
                                  )}
                                </div>
                              )}
                            </div>
                            <div className="detail-item">
                              <span className="detail-label">Interne Notizen</span>
                              {editingField?.orderId === order.id && editingField?.field === 'internal_notes' ? (
                                <div className="field-edit-wrapper">
                                  <textarea
                                    value={editingField.value || ''}
                                    onChange={(e) => setEditingField({...editingField, value: e.target.value})}
                                    className="field-edit-textarea"
                                    rows={2}
                                    style={{ fontSize: '0.875rem', color: '#64748b' }}
                                  />
                                  <div className="field-edit-actions">
                                    <Button size="sm" variant="ghost" onClick={cancelEditingField} className="field-cancel-btn">
                                      Abbrechen
                                    </Button>
                                    <Button size="sm" onClick={saveFieldEdit} className="field-save-btn">
                                      <CheckCircle size={14} />
                                      Speichern
                                    </Button>
                                  </div>
                                </div>
                              ) : (
                                <div className="detail-value-with-edit">
                                  <span className="detail-value" style={{ fontSize: '0.875rem', color: '#64748b' }} data-testid="internal-notes">{order.internal_notes || 'N/A'}</span>
                                  {order.status !== 'verrechnet' && (
                                    <Edit
                                      size={14}
                                      className="field-edit-icon"
                                      onClick={() => startEditingField(order.id, 'internal_notes', order.internal_notes)}
                                    />
                                  )}
                                </div>
                              )}
                            </div>
                            <div className="detail-item">
                              <span className="detail-label">Kostendach</span>
                              {editingField?.orderId === order.id && editingField?.field === 'total_amount' ? (
                                <div className="field-edit-wrapper">
                                  <Input
                                    value={editingField.value}
                                    onChange={(e) => setEditingField({...editingField, value: e.target.value})}
                                    className="field-edit-input"
                                  />
                                  <div className="field-edit-actions">
                                    <Button size="sm" variant="ghost" onClick={cancelEditingField} className="field-cancel-btn">
                                      Abbrechen
                                    </Button>
                                    <Button size="sm" onClick={saveFieldEdit} className="field-save-btn">
                                      <CheckCircle size={14} />
                                      Speichern
                                    </Button>
                                  </div>
                                </div>
                              ) : (
                                <div className="detail-value-with-edit">
                                  <span className="detail-value detail-amount" data-testid="total-amount">{order.total_amount || 'N/A'}</span>
                                  {order.status !== 'verrechnet' && (
                                    <Edit
                                      size={14}
                                      className="field-edit-icon"
                                      onClick={() => startEditingField(order.id, 'total_amount', order.total_amount)}
                                    />
                                  )}
                                </div>
                              )}
                            </div>
                            <div className="detail-item detail-clickable" onClick={() => viewOriginalFile(order)}>
                              <span className="detail-label">Quelldatei</span>
                              <span className="detail-value detail-link" data-testid="filename">
                                <Files size={14} className="inline-icon" />
                                {order.filename || 'N/A'}
                              </span>
                            </div>
                            <div className="detail-item full-width">
                              <span className="detail-label">Auftragsbeschreibung</span>
                              {editingField?.orderId === order.id && editingField?.field === 'job_description' ? (
                                <div className="field-edit-wrapper">
                                  <textarea
                                    value={editingField.value}
                                    onChange={(e) => setEditingField({...editingField, value: e.target.value})}
                                    className="field-edit-textarea"
                                    rows={3}
                                  />
                                  <div className="field-edit-actions">
                                    <Button size="sm" variant="ghost" onClick={cancelEditingField} className="field-cancel-btn">
                                      Abbrechen
                                    </Button>
                                    <Button size="sm" onClick={saveFieldEdit} className="field-save-btn">
                                      <CheckCircle size={14} />
                                      Speichern
                                    </Button>
                                  </div>
                                </div>
                              ) : (
                                <div className="detail-value-with-edit">
                                  <span className="detail-value detail-multiline" data-testid="job-description">{order.job_description || 'N/A'}</span>
                                  {order.status !== 'verrechnet' && (
                                    <Edit
                                      size={14}
                                      className="field-edit-icon"
                                      onClick={() => startEditingField(order.id, 'job_description', order.job_description)}
                                    />
                                  )}
                                </div>
                              )}
                            </div>
                            <div className="detail-item full-width">
                              <span className="detail-label">Rechnungsadresse</span>
                              {editingField?.orderId === order.id && editingField?.field === 'billing_address' ? (
                                <div className="field-edit-wrapper">
                                  <textarea
                                    value={editingField.value}
                                    onChange={(e) => setEditingField({...editingField, value: e.target.value})}
                                    className="field-edit-textarea"
                                    rows={2}
                                  />
                                  <div className="field-edit-actions">
                                    <Button size="sm" variant="ghost" onClick={cancelEditingField} className="field-cancel-btn">
                                      Abbrechen
                                    </Button>
                                    <Button size="sm" onClick={saveFieldEdit} className="field-save-btn">
                                      <CheckCircle size={14} />
                                      Speichern
                                    </Button>
                                  </div>
                                </div>
                              ) : (
                                <div className="detail-value-with-edit">
                                  <span className="detail-value detail-multiline" data-testid="billing-address">{order.billing_address || 'N/A'}</span>
                                  {order.status !== 'verrechnet' && (
                                    <Edit
                                      size={14}
                                      className="field-edit-icon"
                                      onClick={() => startEditingField(order.id, 'billing_address', order.billing_address)}
                                    />
                                  )}
                                </div>
                              )}
                            </div>
                            <div className="detail-item full-width">
                              <span className="detail-label">Bemerkungen</span>
                              {editingField?.orderId === order.id && editingField?.field === 'remarks' ? (
                                <div className="field-edit-wrapper">
                                  <textarea
                                    value={editingField.value}
                                    onChange={(e) => setEditingField({...editingField, value: e.target.value})}
                                    className="field-edit-textarea"
                                    rows={2}
                                  />
                                  <div className="field-edit-actions">
                                    <Button size="sm" variant="ghost" onClick={cancelEditingField} className="field-cancel-btn">
                                      Abbrechen
                                    </Button>
                                    <Button size="sm" onClick={saveFieldEdit} className="field-save-btn">
                                      <CheckCircle size={14} />
                                      Speichern
                                    </Button>
                                  </div>
                                </div>
                              ) : (
                                <div className="detail-value-with-edit">
                                  <span className="detail-value detail-multiline" data-testid="remarks">{order.remarks || 'N/A'}</span>
                                  {order.status !== 'verrechnet' && (
                                    <Edit
                                      size={14}
                                      className="field-edit-icon"
                                      onClick={() => startEditingField(order.id, 'remarks', order.remarks)}
                                    />
                                  )}
                                </div>
                              )}
                            </div>

                            {/* Rapport Overview */}
                            {(order.reports?.length > 0 || order.materials?.length > 0) && (
                              <div className="detail-item full-width rapport-overview">
                                <span className="detail-label rapport-label">Rapportierte Arbeiten</span>
                                <div className="rapport-summary">
                                  {order.reports && order.reports.length > 0 && (
                                    <div className="rapport-reports">
                                      <strong>Termine:</strong>
                                      {order.reports.map((report, idx) => (
                                        <div key={idx} className="rapport-entry-item">
                                          <span className="rapport-date">
                                            {report.date ? new Date(report.date).toLocaleDateString('de-CH') : 'N/A'}
                                            {report.time && `, ${report.time} Uhr`}
                                          </span>
                                          {report.work_performed && (
                                            <span className="rapport-work">→ {report.work_performed}</span>
                                          )}
                                          {report.hours_spent && (
                                            <span className="rapport-hours">({report.hours_spent} Std.)</span>
                                          )}
                                        </div>
                                      ))}
                                      
                                      {/* Reports Total */}
                                      {(() => {
                                        const totalHours = order.reports.reduce((sum, r) => sum + (parseFloat(r.hours_spent) || 0), 0);
                                        const totalCost = order.reports.reduce((sum, r) => {
                                          const hours = parseFloat(r.hours_spent) || 0;
                                          const rate = parseFloat(r.hourly_rate) || 115.00;
                                          return sum + (hours * rate);
                                        }, 0);
                                        
                                        const isActiveStatus = order.status === 'offen' || order.status === 'terminiert' || order.status === 'in_bearbeitung';
                                        const isBillingStatus = order.status === 'erledigt' || order.status === 'verrechnet' || order.status === 'archiv';
                                        
                                        if (totalHours > 0) {
                                          return (
                                            <div className="billing-totals-inline">
                                              <div className="billing-total-item">
                                                <span className="billing-label">Gesamter Stundenaufwand:</span>
                                                <span className="billing-value">{totalHours.toFixed(2)} Std.</span>
                                              </div>
                                              {isBillingStatus && (
                                                <div className="billing-total-item grand">
                                                  <span className="billing-label">Gesamtbetrag Ausführungen:</span>
                                                  <span className="billing-value">CHF {totalCost.toFixed(2)}</span>
                                                </div>
                                              )}
                                            </div>
                                          );
                                        }
                                        return null;
                                      })()}
                                    </div>
                                  )}
                                  
                                  {order.materials && order.materials.length > 0 && (
                                    <div className="rapport-materials">
                                      <strong>Material:</strong>
                                      {order.materials.map((material, idx) => {
                                        const quantity = parseFloat(material.quantity) || 0;
                                        const price = parseFloat(material.price) || 0;
                                        const total = quantity && price ? (quantity * price).toFixed(2) : null;
                                        
                                        return (
                                        <div key={idx} className="rapport-entry-item">
                                          <span className="material-name">{material.material}</span>
                                          {material.article_number && (
                                            <span className="material-article">
                                              Art.Nr.: {material.article_number}
                                            </span>
                                          )}
                                          {material.quantity && (
                                            <span className="material-quantity">
                                              {material.quantity} {material.unit || ''}
                                            </span>
                                          )}
                                          {material.price && (
                                            <span className="material-price">
                                              CHF {parseFloat(material.price).toFixed(2)}/Stk
                                            </span>
                                          )}
                                          {total && (
                                            <span className="material-total">
                                              Total: CHF {total}
                                            </span>
                                          )}
                                        </div>
                                        );
                                      })}
                                      
                                      {/* Material Grand Total - Only for erledigt, verrechnet, archiv */}
                                      {(order.status === 'erledigt' || order.status === 'verrechnet' || order.status === 'archiv') && (() => {
                                        const grandTotal = order.materials.reduce((sum, material) => {
                                          const quantity = parseFloat(material.quantity) || 0;
                                          const price = parseFloat(material.price) || 0;
                                          return sum + (quantity * price);
                                        }, 0);
                                        if (grandTotal > 0) {
                                          return (
                                            <div className="billing-totals-inline">
                                              <div className="billing-total-item grand">
                                                <span className="billing-label">Gesamttotal Material:</span>
                                                <span className="billing-value">CHF {grandTotal.toFixed(2)}</span>
                                              </div>
                                            </div>
                                          );
                                        }
                                        return null;
                                      })()}
                                    </div>
                                  )}
                                </div>
                              </div>
                            )}

                            <div className="detail-item full-width">
                              <span className="detail-label">Status</span>
                              <div className="status-container">
                                <span className={`status-badge ${getStatusInfo(order.status, order.archived).color}`} data-testid={`status-${order.id}`}>
                                  {getStatusInfo(order.status, order.archived).icon} {getStatusInfo(order.status, order.archived).label}
                                </span>
                                <div className="status-actions">
                                  {order.status === 'offen' && (
                                    <Button
                                      variant="ghost"
                                      size="sm"
                                      onClick={() => updateOrderStatus(order.id, 'terminiert')}
                                      className="status-action-btn"
                                      title="Status zu Terminiert ändern"
                                    >
                                      → Terminiert
                                    </Button>
                                  )}
                                  {order.status === 'terminiert' && (
                                    <>
                                      <Button
                                        variant="ghost"
                                        size="sm"
                                        onClick={() => updateOrderStatus(order.id, 'offen')}
                                        className="status-action-btn"
                                        title="Zurück zu Offen"
                                      >
                                        ← Offen
                                      </Button>
                                      <Button
                                        variant="ghost"
                                        size="sm"
                                        onClick={() => updateOrderStatus(order.id, 'in_bearbeitung')}
                                        className="status-action-btn"
                                        title="Status zu In Bearbeitung ändern"
                                      >
                                        → In Bearbeitung
                                      </Button>
                                    </>
                                  )}
                                  {order.status === 'in_bearbeitung' && (
                                    <>
                                      <Button
                                        variant="ghost"
                                        size="sm"
                                        onClick={() => updateOrderStatus(order.id, 'terminiert')}
                                        className="status-action-btn"
                                        title="Zurück zu Terminiert"
                                      >
                                        ← Terminiert
                                      </Button>
                                    </>
                                  )}
                                  {order.status === 'erledigt' && (
                                    <>
                                      <Button
                                        variant="ghost"
                                        size="sm"
                                        onClick={() => updateOrderStatus(order.id, 'in_bearbeitung')}
                                        className="status-action-btn"
                                        title="Zurück zu In Bearbeitung"
                                      >
                                        ← In Bearbeitung
                                      </Button>
                                      {currentView === 'billing' && (
                                        <Button
                                          variant="ghost"
                                          size="sm"
                                          onClick={() => updateOrderStatus(order.id, 'verrechnet')}
                                          className="status-action-btn status-action-primary"
                                          title="Als verrechnet markieren"
                                        >
                                          → Verrechnet
                                        </Button>
                                      )}
                                    </>
                                  )}
                                  {order.status === 'verrechnet' && (
                                    <Button
                                      variant="ghost"
                                      size="sm"
                                      onClick={() => updateOrderStatus(order.id, 'erledigt')}
                                      className="status-action-btn"
                                      title="Zurück zu Erledigt"
                                    >
                                      ← Erledigt
                                    </Button>
                                  )}
                                </div>
                              </div>
                            </div>
                          </div>

                          {/* Rapport Button - Highlighted */}
                          <div className="rapport-button-container">
                            <Button
                              data-testid={`rapport-button-${order.id}`}
                              variant="default"
                              size="lg"
                              onClick={() => openRapportDialog(order)}
                              className="rapport-button"
                              disabled={order.status === 'verrechnet'}
                            >
                              <Edit size={20} />
                              <span>Rapport bearbeiten</span>
                            </Button>
                            
                            {/* Erledigt Button for "in_bearbeitung" status */}
                            {order.status === 'in_bearbeitung' && (
                              <Button
                                size="lg"
                                onClick={() => updateOrderStatus(order.id, 'erledigt')}
                                className="erledigt-button"
                                title="Als erledigt markieren - Auftrag geht zur Abrechnung"
                              >
                                <CheckCircle size={20} />
                                <span>Erledigt</span>
                              </Button>
                            )}
                            
                            {order.status === 'verrechnet' && (
                              <p className="rapport-disabled-hint">Verrechnete Aufträge können nicht bearbeitet werden</p>
                            )}
                          </div>
                          
                          <div className="order-actions">
                            <Button
                              data-testid={`copy-button-detail-${order.id}`}
                              variant="outline"
                              size="sm"
                              onClick={() => copyOrderDetails(order)}
                              className="action-btn-inline"
                              title="In Zwischenablage kopieren"
                            >
                              {copiedId === order.id ? (
                                <CheckCircle size={16} className="text-green-500" />
                              ) : (
                                <Copy size={16} />
                              )}
                              <span>Kopieren</span>
                            </Button>
                            <Button
                              data-testid={`source-button-detail-${order.id}`}
                              variant="outline"
                              size="sm"
                              onClick={() => viewCombinedPDF(order)}
                              className="action-btn-inline"
                              title="Quelldatei mit Auftrag ansehen"
                            >
                              <Files size={16} />
                              <span>Quelldatei</span>
                            </Button>
                            <Button
                              data-testid={`view-button-detail-${order.id}`}
                              variant="outline"
                              size="sm"
                              onClick={() => viewOrderPDF(order)}
                              className="action-btn-inline"
                              title="PDF ansehen"
                            >
                              <Eye size={16} />
                              <span>Ansehen</span>
                            </Button>
                            <Button
                              data-testid={`pdf-button-detail-${order.id}`}
                              variant="outline"
                              size="sm"
                              onClick={() => downloadOrderPDF(order)}
                              className="action-btn-inline"
                              title="PDF herunterladen"
                            >
                              <FileDown size={16} />
                              <span>Herunterladen</span>
                            </Button>
                            <Button
                              data-testid={`print-button-detail-${order.id}`}
                              variant="outline"
                              size="sm"
                              onClick={() => printOrderPDF(order)}
                              className="action-btn-inline"
                              title="Drucken"
                            >
                              <Printer size={16} />
                              <span>Drucken</span>
                            </Button>
                            <Button
                              data-testid={`delete-button-detail-${order.id}`}
                              variant="outline"
                              size="sm"
                              onClick={() => currentView === 'archived' ? restoreOrder(order.id) : deleteOrder(order.id)}
                              className={`action-btn-inline ${currentView === 'archived' ? 'restore-btn-inline' : 'delete-btn-inline'}`}
                              title={currentView === 'archived' ? "Auftrag wiederherstellen" : "Auftrag archivieren"}
                            >
                              {currentView === 'archived' ? <RotateCcw size={16} /> : <Trash2 size={16} />}
                              <span>{currentView === 'archived' ? 'Wiederherstellen' : 'Löschen'}</span>
                            </Button>
                          </div>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </>
      )}

      {/* Suppliers Section */}
      {currentSection === 'suppliers' && (
        <Card className="section-card">
          <CardHeader>
            <CardTitle>Lieferanten ({suppliers.length})</CardTitle>
            <CardDescription>Verwalten Sie Ihre Lieferanten</CardDescription>
          </CardHeader>
          <CardContent>
            {suppliers.length === 0 ? (
              <div className="empty-state">
                <Files size={64} className="empty-icon" />
                <p className="empty-text">Keine Lieferanten gefunden</p>
                <p className="empty-hint">Lieferanten werden automatisch aus hochgeladenen Materiallisten gelernt</p>
              </div>
            ) : (
              <div className="data-table">
                <table>
                  <thead>
                    <tr>
                      <th>Lieferantenname</th>
                      <th>Erstellt am</th>
                      <th>Zuletzt aktualisiert</th>
                    </tr>
                  </thead>
                  <tbody>
                    {suppliers.map((supplier) => (
                      <tr key={supplier.id}>
                        <td className="supplier-name">{supplier.name}</td>
                        <td>{new Date(supplier.created_at).toLocaleDateString('de-CH', { year: 'numeric', month: '2-digit', day: '2-digit' })}</td>
                        <td>{new Date(supplier.updated_at).toLocaleDateString('de-CH', { year: 'numeric', month: '2-digit', day: '2-digit' })}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Products/Material Pool Section */}
      {currentSection === 'products' && (
        <Card className="section-card">
          <CardHeader>
            <CardTitle>Materialpool ({materialPool.length})</CardTitle>
            <CardDescription>Alle gelernten Materialien mit aktuellen Preisen</CardDescription>
          </CardHeader>
          <CardContent>
            {materialPool.length === 0 ? (
              <div className="empty-state">
                <Archive size={64} className="empty-icon" />
                <p className="empty-text">Kein Material im Pool</p>
                <p className="empty-hint">Materialien werden automatisch aus hochgeladenen Listen gelernt</p>
              </div>
            ) : (
              <div className="data-table">
                <table>
                  <thead>
                    <tr>
                      <th>Artikelnummer</th>
                      <th>Materialname</th>
                      <th>Preis (CHF)</th>
                      <th>Einheit</th>
                      <th>Lieferant</th>
                      <th>Zuletzt aktualisiert</th>
                    </tr>
                  </thead>
                  <tbody>
                    {materialPool.map((material) => (
                      <tr key={material.id}>
                        <td className="article-number">{material.article_number}</td>
                        <td>{material.material_name}</td>
                        <td className="price">CHF {parseFloat(material.price).toFixed(2)}</td>
                        <td>{material.unit || '-'}</td>
                        <td>{material.supplier_name || '-'}</td>
                        <td>{new Date(material.last_updated).toLocaleDateString('de-CH', { year: 'numeric', month: '2-digit', day: '2-digit' })}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Customers Section */}
      {currentSection === 'customers' && (
        <Card className="section-card">
          <CardHeader>
            <CardTitle>Kunden ({customers.length})</CardTitle>
            <CardDescription>Alle Auftraggeber (automatisch gelernt aus Aufträgen)</CardDescription>
          </CardHeader>
          <CardContent>
            {customers.length === 0 ? (
              <div className="empty-state">
                <UserIcon size={64} className="empty-icon" />
                <p className="empty-text">Keine Kunden gefunden</p>
                <p className="empty-hint">Kunden werden automatisch aus dem Auftraggeber-Feld gelernt</p>
              </div>
            ) : (
              <div className="data-table">
                <table>
                  <thead>
                    <tr>
                      <th>Kundenname</th>
                      <th>Kontaktinfo</th>
                      <th>Erstellt am</th>
                    </tr>
                  </thead>
                  <tbody>
                    {customers.map((customer) => (
                      <tr key={customer.id}>
                        <td className="customer-name">{customer.name}</td>
                        <td>{customer.contact_info || '-'}</td>
                        <td>{new Date(customer.created_at).toLocaleDateString('de-CH', { year: 'numeric', month: '2-digit', day: '2-digit' })}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Users Section - Admin only */}
      {currentSection === 'users' && currentUser?.role === 'admin' && (
        <UserManagement currentUser={currentUser} />
      )}

      {/* Audit Log Section - Admin only */}
      {currentSection === 'audit' && currentUser?.role === 'admin' && (
        <AuditLog />
      )}

      {/* Settings Section - Admin only */}
      {currentSection === 'settings' && currentUser?.role === 'admin' && (
        <TenantSettings />
      )}

      {/* Reports Section - Admin only */}
      {currentSection === 'reports' && currentUser?.role === 'admin' && (
        <Reports />
      )}
    </main>
  </div>
</div>

      {/* Rapport Dialog */}
      <RapportDialog
        open={rapportDialogOpen}
        onOpenChange={setRapportDialogOpen}
        order={selectedOrder}
        onUpdate={handleRapportUpdate}
      />

      {/* Manual Order Creation Dialog */}
      <Dialog open={showManualOrderDialog} onOpenChange={setShowManualOrderDialog}>
        <DialogContent className="manual-order-dialog">
          <DialogHeader>
            <DialogTitle>Auftrag manuell erstellen</DialogTitle>
            <DialogDescription>
              Erstellen Sie einen neuen Auftrag manuell. Geben Sie die Auftragsdetails ein.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleManualOrderSubmit} className="manual-order-form">
            <div className="form-group">
              <Label htmlFor="manual-client">Auftraggeber (Kunde) *</Label>
              <div className="autocomplete-wrapper">
                <Input
                  id="manual-client"
                  value={manualOrderData.client}
                  onChange={(e) => handleClientInputChange(e.target.value)}
                  required
                  placeholder="Kunde eingeben..."
                />
                {showCustomerSuggestions && customerSuggestions.length > 0 && (
                  <div className="autocomplete-suggestions">
                    {customerSuggestions.map((customer) => (
                      <div
                        key={customer.id}
                        className="autocomplete-item"
                        onClick={() => selectCustomer(customer.name)}
                      >
                        {customer.name}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
            
            <div className="form-row">
              <div className="form-group">
                <Label htmlFor="manual-property">Liegenschaft</Label>
                <Input
                  id="manual-property"
                  value={manualOrderData.property_name}
                  onChange={(e) => setManualOrderData({ ...manualOrderData, property_name: e.target.value })}
                  placeholder="Liegenschaft..."
                />
              </div>
              <div className="form-group">
                <Label htmlFor="manual-location">Ort</Label>
                <Input
                  id="manual-location"
                  value={manualOrderData.location}
                  onChange={(e) => setManualOrderData({ ...manualOrderData, location: e.target.value })}
                  placeholder="Ort..."
                />
              </div>
            </div>

            <div className="form-row">
              <div className="form-group">
                <Label htmlFor="manual-object">Objekt</Label>
                <Input
                  id="manual-object"
                  value={manualOrderData.object_info}
                  onChange={(e) => setManualOrderData({ ...manualOrderData, object_info: e.target.value })}
                  placeholder="Objekt..."
                />
              </div>
              <div className="form-group">
                <Label htmlFor="manual-contact">Kontaktperson</Label>
                <Input
                  id="manual-contact"
                  value={manualOrderData.contact_person}
                  onChange={(e) => setManualOrderData({ ...manualOrderData, contact_person: e.target.value })}
                  placeholder="Kontaktperson..."
                />
              </div>
            </div>

            <div className="form-group">
              <Label htmlFor="manual-job">Auftragsbeschreibung</Label>
              <textarea
                id="manual-job"
                value={manualOrderData.job_description}
                onChange={(e) => setManualOrderData({ ...manualOrderData, job_description: e.target.value })}
                placeholder="Beschreibung..."
                rows={3}
                className="textarea-input"
              />
            </div>

            <div className="form-group">
              <Label htmlFor="manual-billing">Rechnungsadresse</Label>
              <textarea
                id="manual-billing"
                value={manualOrderData.billing_address}
                onChange={(e) => setManualOrderData({ ...manualOrderData, billing_address: e.target.value })}
                placeholder="Rechnungsadresse..."
                rows={2}
                className="textarea-input"
              />
            </div>

            <div className="form-row">
              <div className="form-group">
                <Label htmlFor="manual-total">Kostendach</Label>
                <Input
                  id="manual-total"
                  value={manualOrderData.total_amount}
                  onChange={(e) => setManualOrderData({ ...manualOrderData, total_amount: e.target.value })}
                  placeholder="z.B. CHF 5'000"
                />
              </div>
              <div className="form-group">
                <Label htmlFor="manual-order-num">Externe Auftragsnummer</Label>
                <Input
                  id="manual-order-num"
                  value={manualOrderData.order_number}
                  onChange={(e) => setManualOrderData({ ...manualOrderData, order_number: e.target.value })}
                  placeholder="Auftragsnummer..."
                />
              </div>
            </div>

            <div className="form-group">
              <Label htmlFor="manual-remarks">Bemerkungen</Label>
              <textarea
                id="manual-remarks"
                value={manualOrderData.remarks}
                onChange={(e) => setManualOrderData({ ...manualOrderData, remarks: e.target.value })}
                placeholder="Bemerkungen..."
                rows={2}
                className="textarea-input"
              />
            </div>

            <div className="form-actions">
              <Button type="button" variant="outline" onClick={() => setShowManualOrderDialog(false)}>
                Abbrechen
              </Button>
              <Button type="submit">
                Auftrag erstellen
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}

export default App;