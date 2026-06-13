import React, { useEffect, useState } from 'react';
import {
  Table,
  Card,
  Input,
  Select,
  Button,
  Space,
  Tag,
  Popconfirm,
  Modal,
  Form,
  InputNumber,
  message,
  Tooltip,
} from 'antd';
import { PlusOutlined, ReloadOutlined, SearchOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import dayjs from 'dayjs';
import {
  deviceApi,
  Device,
  DeviceCreate,
  DeviceUpdate,
  DeviceListResponse,
} from '@/services/device';
import { useAuthStore } from '@/stores/auth';

const { Option } = Select;

const DevicesPage: React.FC = () => {
  const navigate = useNavigate();
  const user = useAuthStore((s) => s.user);
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<Device[]>([]);
  const [total, setTotal] = useState(0);
  const [pagination, setPagination] = useState({ current: 1, pageSize: 20 });
  const [filters, setFilters] = useState({
    search: '',
    device_type: undefined,
    status: undefined,
    importance: undefined,
  });
  const [modalOpen, setModalOpen] = useState(false);
  const [editingDevice, setEditingDevice] = useState<Device | null>(null);
  const [form] = Form.useForm();

  const canEdit = user?.role === 'admin' || user?.role === 'manager' || user?.role === 'engineer';

  const loadData = async () => {
    setLoading(true);
    try {
      const res = await deviceApi.list({
        skip: (pagination.current - 1) * pagination.pageSize,
        limit: pagination.pageSize,
        ...filters,
      });
      setData(res.items);
      setTotal(res.total);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [pagination.current, pagination.pageSize]);

  const handleSearch = () => {
    setPagination({ ...pagination, current: 1 });
    loadData();
  };

  const handleReset = () => {
    setFilters({ search: '', device_type: undefined, status: undefined, importance: undefined });
    setPagination({ ...pagination, current: 1 });
    setTimeout(loadData, 100);
  };

  const openCreateModal = () => {
    setEditingDevice(null);
    form.resetFields();
    setModalOpen(true);
  };

  const openEditModal = (device: Device) => {
    setEditingDevice(device);
    form.setFieldsValue(device);
    setModalOpen(true);
  };

  const handleSubmit = async () => {
    try {
      const values = await form.validateFields();
      if (editingDevice) {
        await deviceApi.update(editingDevice.id, values);
        message.success('更新成功');
      } else {
        await deviceApi.create(values as DeviceCreate);
        message.success('创建成功');
      }
      setModalOpen(false);
      loadData();
    } catch (e) {
      // error handled
    }
  };

  const handleDelete = async (id: number) => {
    await deviceApi.delete(id);
    message.success('已归档');
    loadData();
  };

  const handleScan = async () => {
    await deviceApi.scan({ all_devices: true });
    message.success('已提交扫描任务');
  };

  const statusColor = (status: string) => {
    const colors: Record<string, string> = {
      online: 'green',
      offline: 'default',
      maintenance: 'gold',
      error: 'red',
    };
    return colors[status] || 'default';
  };

  const importanceColor = (level: string) => {
    const colors: Record<string, string> = {
      critical: 'red',
      high: 'orange',
      medium: 'gold',
      low: 'blue',
    };
    return colors[level] || 'default';
  };

  const typeLabel = (type: string) => {
    const labels: Record<string, string> = {
      router: '路由器',
      switch: '交换机',
      firewall: '防火墙',
      loadbalancer: '负载均衡',
      wireless: '无线',
      other: '其他',
    };
    return labels[type] || type;
  };

  const columns = [
    {
      title: '主机名',
      dataIndex: 'hostname',
      key: 'hostname',
      sorter: (a: Device, b: Device) => a.hostname.localeCompare(b.hostname),
      render: (text: string, record: Device) => (
        <a onClick={() => navigate(`/devices/${record.id}`)}>{text}</a>
      ),
    },
    {
      title: 'IP地址',
      dataIndex: 'ip_address',
      key: 'ip_address',
    },
    {
      title: '类型',
      dataIndex: 'device_type',
      key: 'device_type',
      render: (t: string) => <Tag>{typeLabel(t)}</Tag>,
    },
    {
      title: '重要性',
      dataIndex: 'importance',
      key: 'importance',
      render: (l: string) => <Tag color={importanceColor(l)}>{l.toUpperCase()}</Tag>,
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      render: (s: string) => <Tag color={statusColor(s)}>{s.toUpperCase()}</Tag>,
    },
    {
      title: '健康分',
      dataIndex: 'health_score',
      key: 'health_score',
      render: (score: number) => (
        <span style={{ color: score >= 80 ? '#52c41a' : score >= 60 ? '#faad14' : '#ff4d4f', fontWeight: 600 }}>
          {score}
        </span>
      ),
    },
    {
      title: '本月漂移',
      dataIndex: 'drift_count_month',
      key: 'drift_count_month',
    },
    {
      title: '最近扫描',
      dataIndex: 'last_successful_scan',
      key: 'last_successful_scan',
      render: (t: string) => (t ? dayjs(t).format('MM-DD HH:mm') : '-'),
    },
    {
      title: '操作',
      key: 'actions',
      render: (_: any, record: Device) => (
        <Space>
          {canEdit && (
            <>
              <a onClick={() => openEditModal(record)}>编辑</a>
              <Popconfirm title="确认归档该设备?" onConfirm={() => handleDelete(record.id)}>
                <a style={{ color: '#ff4d4f' }}>归档</a>
              </Popconfirm>
            </>
          )}
        </Space>
      ),
    },
  ];

  return (
    <Card
      title="设备管理"
      extra={
        <Space>
          <Button icon={<ReloadOutlined />} onClick={handleScan}>
            扫描全部
          </Button>
          {canEdit && (
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreateModal}>
              新增设备
            </Button>
          )}
        </Space>
      }
    >
      <Space style={{ marginBottom: 16 }} wrap>
        <Input
          placeholder="搜索主机名/IP"
          prefix={<SearchOutlined />}
          value={filters.search}
          onChange={(e) => setFilters({ ...filters, search: e.target.value })}
          onPressEnter={handleSearch}
          style={{ width: 240 }}
          allowClear
        />
        <Select
          placeholder="设备类型"
          value={filters.device_type}
          onChange={(v) => setFilters({ ...filters, device_type: v })}
          style={{ width: 140 }}
          allowClear
        >
          <Option value="router">路由器</Option>
          <Option value="switch">交换机</Option>
          <Option value="firewall">防火墙</Option>
          <Option value="loadbalancer">负载均衡</Option>
        </Select>
        <Select
          placeholder="状态"
          value={filters.status}
          onChange={(v) => setFilters({ ...filters, status: v })}
          style={{ width: 120 }}
          allowClear
        >
          <Option value="online">在线</Option>
          <Option value="offline">离线</Option>
          <Option value="error">异常</Option>
        </Select>
        <Select
          placeholder="重要性"
          value={filters.importance}
          onChange={(v) => setFilters({ ...filters, importance: v })}
          style={{ width: 120 }}
          allowClear
        >
          <Option value="critical">P0 关键</Option>
          <Option value="high">P1 高</Option>
          <Option value="medium">P2 中</Option>
          <Option value="low">P3 低</Option>
        </Select>
        <Button type="primary" onClick={handleSearch}>
          查询
        </Button>
        <Button onClick={handleReset}>重置</Button>
      </Space>

      <Table
        loading={loading}
        dataSource={data}
        columns={columns}
        rowKey="id"
        pagination={{
          ...pagination,
          total,
          showSizeChanger: true,
          showTotal: (t) => `共 ${t} 条`,
          onChange: (page, pageSize) => setPagination({ current: page, pageSize }),
        }}
      />

      <Modal
        title={editingDevice ? '编辑设备' : '新增设备'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={handleSubmit}
        width={720}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="hostname" label="主机名" rules={[{ required: true }]}>
                <Input />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="ip_address" label="IP地址" rules={[{ required: true }]}>
                <Input />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="device_type" label="设备类型" rules={[{ required: true }]}>
                <Select>
                  <Option value="router">路由器</Option>
                  <Option value="switch">交换机</Option>
                  <Option value="firewall">防火墙</Option>
                  <Option value="loadbalancer">负载均衡</Option>
                  <Option value="wireless">无线</Option>
                  <Option value="other">其他</Option>
                </Select>
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="importance" label="重要性">
                <Select defaultValue="medium">
                  <Option value="critical">P0 关键</Option>
                  <Option value="high">P1 高</Option>
                  <Option value="medium">P2 中</Option>
                  <Option value="low">P3 低</Option>
                </Select>
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="vendor" label="厂商">
                <Input placeholder="如: Cisco, Huawei, H3C" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="model" label="型号">
                <Input />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="site" label="站点">
                <Input />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="location" label="位置">
                <Input />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="username" label="登录用户名">
                <Input />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="password" label="登录密码">
                <Input.Password />
              </Form.Item>
            </Col>
            <Col span={24}>
              <Form.Item name="description" label="描述">
                <Input.TextArea rows={3} />
              </Form.Item>
            </Col>
          </Row>
        </Form>
      </Modal>
    </Card>
  );
};

const Row: React.FC<any> = ({ children, ...props }) => (
  <div style={{ display: 'flex', flexWrap: 'wrap', ...props }}>{children}</div>
);

const Col: React.FC<any> = ({ children, span, ...props }) => {
  const width = (span / 24) * 100;
  return (
    <div style={{ width: `${width}%`, padding: '0 8px', ...props }}>{children}</div>
  );
};

export default DevicesPage;
