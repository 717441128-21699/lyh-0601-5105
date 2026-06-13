import React, { useEffect, useState } from 'react';
import { Table, Card, Select, Button, Space, Tag } from 'antd';
import { SearchOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { reportApi, AuditLog } from '@/services/report';

const { Option } = Select;

const AuditLogsPage: React.FC = () => {
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<AuditLog[]>([]);
  const [total, setTotal] = useState(0);
  const [pagination, setPagination] = useState({ current: 1, pageSize: 20 });
  const [filters, setFilters] = useState({
    action: undefined,
    resource_type: undefined,
    user_id: undefined,
  });

  useEffect(() => {
    loadData();
  }, [pagination.current, pagination.pageSize]);

  const loadData = async () => {
    setLoading(true);
    try {
      const res = await reportApi.getAuditLogs({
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

  const actionColor = (action: string) => {
    const colors: Record<string, string> = {
      login: 'blue',
      logout: 'default',
      create: 'green',
      update: 'orange',
      delete: 'red',
      approve: 'purple',
      reject: 'red',
      rollback: 'cyan',
      scan: 'geekblue',
      export: 'magenta',
      notification: 'gold',
      escalation: 'red',
    };
    return colors[action] || 'default';
  };

  const columns = [
    {
      title: 'ID',
      dataIndex: 'id',
      key: 'id',
      width: 80,
    },
    {
      title: '操作',
      dataIndex: 'action',
      key: 'action',
      width: 120,
      render: (a: string) => <Tag color={actionColor(a)}>{a.toUpperCase()}</Tag>,
    },
    {
      title: '资源类型',
      dataIndex: 'resource_type',
      key: 'resource_type',
      width: 120,
    },
    {
      title: '资源ID',
      dataIndex: 'resource_id',
      key: 'resource_id',
      width: 100,
    },
    {
      title: '用户',
      dataIndex: 'username',
      key: 'username',
      width: 120,
      render: (u: string | null, r: AuditLog) => u || `#${r.user_id || 'system'}`,
    },
    {
      title: '描述',
      dataIndex: 'description',
      key: 'description',
      ellipsis: true,
    },
    {
      title: 'IP地址',
      dataIndex: 'ip_address',
      key: 'ip_address',
      width: 140,
      render: (ip: string | null) => ip || '-',
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 80,
      render: (s: string) => (
        <Tag color={s === 'success' ? 'green' : 'red'}>{s === 'success' ? '成功' : '失败'}</Tag>
      ),
    },
    {
      title: '时间',
      dataIndex: 'created_at',
      key: 'created_at',
      width: 180,
      render: (t: string) => dayjs(t).format('YYYY-MM-DD HH:mm:ss'),
    },
  ];

  const actions = [
    'login', 'logout', 'create', 'update', 'delete',
    'approve', 'reject', 'rollback', 'scan', 'export',
    'notification', 'escalation'
  ];

  const resourceTypes = [
    'auth', 'device', 'ticket', 'snapshot', 'user', 'report'
  ];

  return (
    <Card title="审计日志">
      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          placeholder="操作类型"
          value={filters.action}
          onChange={(v) => setFilters({ ...filters, action: v })}
          style={{ width: 160 }}
          allowClear
        >
          {actions.map((a) => (
            <Option key={a} value={a}>{a.toUpperCase()}</Option>
          ))}
        </Select>
        <Select
          placeholder="资源类型"
          value={filters.resource_type}
          onChange={(v) => setFilters({ ...filters, resource_type: v })}
          style={{ width: 160 }}
          allowClear
        >
          {resourceTypes.map((r) => (
            <Option key={r} value={r}>{r}</Option>
          ))}
        </Select>
        <Button type="primary" onClick={() => {
          setPagination({ ...pagination, current: 1 });
          loadData();
        }}>
          查询
        </Button>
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
    </Card>
  );
};

export default AuditLogsPage;
