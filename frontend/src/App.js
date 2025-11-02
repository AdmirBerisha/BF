import React, { useState, useEffect } from 'react';
import '@/App.css';
import axios from 'axios';
import { Upload, FileText, Trash2, Copy, CheckCircle } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { toast } from 'sonner';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

function App() {
  const [orders, setOrders] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [copiedId, setCopiedId] = useState(null);

  useEffect(() => {
    fetchOrders();
  }, []);

  const fetchOrders = async () => {
    try {
      const response = await axios.get(`${API}/orders`);
      setOrders(response.data);
    } catch (error) {
      console.error('Error fetching orders:', error);
      toast.error('Failed to load orders');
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

    const files = e.dataTransfer.files;
    if (files && files[0]) {
      await uploadFile(files[0]);
    }
  };

  const handleFileSelect = async (e) => {
    const files = e.target.files;
    if (files && files[0]) {
      await uploadFile(files[0]);
    }
  };

  const uploadFile = async (file) => {
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      toast.error('Please upload a PDF file');
      return;
    }

    setUploading(true);
    const formData = new FormData();
    formData.append('file', file);

    try {
      const response = await axios.post(`${API}/extract-order`, formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });
      toast.success('Order extracted successfully!');
      await fetchOrders();
    } catch (error) {
      console.error('Error uploading file:', error);
      toast.error(error.response?.data?.detail || 'Failed to extract order');
    } finally {
      setUploading(false);
    }
  };

  const deleteOrder = async (orderId) => {
    try {
      await axios.delete(`${API}/orders/${orderId}`);
      toast.success('Order deleted');
      await fetchOrders();
    } catch (error) {
      console.error('Error deleting order:', error);
      toast.error('Failed to delete order');
    }
  };

  const copyOrderDetails = (order) => {
    const details = `Property: ${order.property_name || 'N/A'}
Location: ${order.location || 'N/A'}
Object: ${order.object_info || 'N/A'}
Contact: ${order.contact_person || 'N/A'}
Job Description: ${order.job_description || 'N/A'}
Billing Address: ${order.billing_address || 'N/A'}
Total Amount: ${order.total_amount || 'N/A'}
Order Number: ${order.order_number || 'N/A'}`;
    
    navigator.clipboard.writeText(details);
    setCopiedId(order.id);
    toast.success('Copied to clipboard!');
    setTimeout(() => setCopiedId(null), 2000);
  };

  return (
    <div className="app-container">
      <div className="content-wrapper">
        <header className="header">
          <div className="header-content">
            <div className="logo-section">
              <FileText className="logo-icon" size={32} />
              <h1 className="title">Order Extraction System</h1>
            </div>
            <p className="subtitle">Extract structured information from your job order PDFs</p>
          </div>
        </header>

        <main className="main-content">
          {/* Upload Section */}
          <Card className="upload-card" data-testid="upload-card">
            <CardHeader>
              <CardTitle>Upload Order PDF</CardTitle>
              <CardDescription>Drag and drop your PDF file or click to browse</CardDescription>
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
                  accept=".pdf"
                  onChange={handleFileSelect}
                  style={{ display: 'none' }}
                />
                <Upload className="upload-icon" size={48} />
                <p className="dropzone-text">
                  {uploading ? 'Extracting order information...' : 'Drop PDF file here or click to browse'}
                </p>
                <p className="dropzone-hint">PDF files only</p>
              </div>
            </CardContent>
          </Card>

          {/* Orders List */}
          <Card className="orders-card" data-testid="orders-card">
            <CardHeader>
              <CardTitle>Extracted Orders ({orders.length})</CardTitle>
              <CardDescription>View and manage your extracted order information</CardDescription>
            </CardHeader>
            <CardContent>
              {orders.length === 0 ? (
                <div className="empty-state" data-testid="empty-state">
                  <FileText size={64} className="empty-icon" />
                  <p className="empty-text">No orders extracted yet</p>
                  <p className="empty-hint">Upload a PDF to get started</p>
                </div>
              ) : (
                <div className="orders-table-container">
                  <table className="orders-table" data-testid="orders-table">
                    <thead>
                      <tr>
                        <th>Order #</th>
                        <th>Property</th>
                        <th>Location</th>
                        <th>Object</th>
                        <th>Contact</th>
                        <th>Job Description</th>
                        <th>Billing Address</th>
                        <th>Total Amount</th>
                        <th>File</th>
                        <th>Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {orders.map((order) => (
                        <tr key={order.id} data-testid={`order-row-${order.id}`}>
                          <td data-testid="order-number">{order.order_number || 'N/A'}</td>
                          <td data-testid="property-name">{order.property_name || 'N/A'}</td>
                          <td data-testid="location">{order.location || 'N/A'}</td>
                          <td data-testid="object-info">{order.object_info || 'N/A'}</td>
                          <td data-testid="contact-person">{order.contact_person || 'N/A'}</td>
                          <td data-testid="job-description">
                            <div className="truncate-text">{order.job_description || 'N/A'}</div>
                          </td>
                          <td data-testid="billing-address">
                            <div className="truncate-text">{order.billing_address || 'N/A'}</div>
                          </td>
                          <td data-testid="total-amount">{order.total_amount || 'N/A'}</td>
                          <td data-testid="filename">{order.filename || 'N/A'}</td>
                          <td>
                            <div className="action-buttons">
                              <Button
                                data-testid={`copy-button-${order.id}`}
                                variant="ghost"
                                size="sm"
                                onClick={() => copyOrderDetails(order)}
                                className="action-button"
                              >
                                {copiedId === order.id ? (
                                  <CheckCircle size={16} className="text-green-500" />
                                ) : (
                                  <Copy size={16} />
                                )}
                              </Button>
                              <Button
                                data-testid={`delete-button-${order.id}`}
                                variant="ghost"
                                size="sm"
                                onClick={() => deleteOrder(order.id)}
                                className="action-button delete-button"
                              >
                                <Trash2 size={16} />
                              </Button>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>
        </main>
      </div>
    </div>
  );
}

export default App;