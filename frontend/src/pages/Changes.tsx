import React, { useEffect, useState } from 'react';
import {
  Table,
  Card,
  Select,
  Button,
  Space,
  Tag,
  Input,
  Row,
  Col,
  Statistic,
} from 'antd';
import { SearchOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import dayjs from 'dayjs';
import { snapshotApi, Change, ChangeListResponse } from '@/services/snapshot';
import { deviceApi } from '@/services/device';

const { Option } = Select;

const ChangesPage: React.FC = () => {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<Change[]>([]);
  const [total, setTotal] = useState(0);
  const [summary, setSummary] = useState<any>({});
  const [pagination, setPagination] = useState({ current: 1, pageSize: 20 });
  const [devices, setDevices] = useState<any[]>([]);
  const [filters, setFilters] = useState({
    device_id: undefined,
    risk_level: undefined,
    module: undefined,
    change_type: undefined,
    is_unauthorized: undefined,
    has_ticket: undefined,
  });

  useEffect(() => {
    loadDevices();
  }, []);

  useEffect(() => {
    loadData();
  }, [pagination.current, pagination.pageSize]);

  const loadDevices = async () => {
    const res = await deviceApi.list({ limit: 200 });
    setDevices(res.items.map((d) => ({ id: d.id, name: d.hostname })));
  };

  const loadData = async () => {
    setLoading(true);
    try {
      const res = await snapshotApi.listChanges({
        skip: (pagination.current - 1) * pagination.pageSize,
        limit: pagination.pageSize,
        ...filters,
      });
      setData(res.items);
      setTotal(res.total);
      setSummary(res.summary);
    } finally {
      setLoading(false);
    }
  };

  const handleSearch = () => {
    setPagination({ ...pagination, current: 1 });
    loadData();
  };

  const riskColor = (level: string) => {
    const colors: Record<string, string> = {
      critical: 'red',
      high: 'orange',
      medium: 'gold',
      low: 'green',
      info: 'blue',
    };
    return colors[level] || 'default';
  };

  const columns = [
    {
      title: 'ID',
      dataIndex: 'id',
      key: 'id',
      width: 60,
    },
    {
      title: '设备',
      dataIndex: 'device_id',
      key: 'device_id',
      render: (did: number) => {
        const d = devices.find((x) => x.id === did);
        return d ? (
          <a onClick={() => navigate(`/devices/${did}`)}>{d.name}</a>
        ) : (
          did
        );
      },
    },
    {
      title: '类型',
      dataIndex: 'change_type',
      key: 'change_type',
      width: 90,
      render: (t: string) => {
        const colors: Record<string, string> = { added: 'green', deleted: 'red', modified: 'gold' };
        return <Tag color={colors[t]}>{t.toUpperCase()}</Tag>;
      },
    },
    {
      title: '风险',
      dataIndex: 'risk_level',
      key: 'risk_level',
      width: 100,
      render: (l: string) => <Tag color={riskColor(l)}>{l.toUpperCase()}</Tag>,
      sorter: (a: Change, b: Change) => a.risk_score - b.risk_score,
    },
    {
      title: '模块',
      dataIndex: 'module',
      key: 'module',
      width: 100,
    },
    {
      title: '变更内容',
      key: 'content',
      ellipsis: true,
      render: (_: any, record: Change) => {
        const c = record.new_content || record.old_content || '';
        return (
          <span style={{ fontFamily: 'monospace', fontSize: 12 }}>
            {c.slice(0, 100)}{c.length > 100 ? '...' : ''}
          </span>
        );
      },
    },
    {
      title: '未授权',
      dataIndex: 'is_unauthorized',
      key: 'is_unauthorized',
      width: 90,
      render: (v: boolean) => (v ? <Tag color="red">是</Tag> : <Tag>否</Tag>),
    },
    {
      title: '工单',
      dataIndex: 'ticket_id',
      key: 'ticket_id',
      width: 80,
      render: (tid: number | null) =>
        tid ? (
          <a onClick={() => navigate(`/tickets/${tid}`)}>查看</a>
        ) : (
          <span style={{ color: 'rgba(0,0,0,0.3)' }}>-</span>
        ),
    },
    {
      title: '检测时间',
      dataIndex: 'detected_at',
      key: 'detected_at',
      width: 160,
      render: (t: string) => dayjs(t).format('YYYY-MM-DD HH:mm:ss'),
    },
    {
      title: '操作',
      key: 'actions',
      width: 80,
      render: (_: any, record: Change) => (
        <a onClick={() => navigate(`/changes/${record.id}`)}>详情</a>
      ),
    },
  ];

  const byRisk = summary.by_risk || {};

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Card>
        <Row gutter={16}>
          <Col span={4}>
            <Statistic
              title="总变更数"
              value={total}
              valueStyle={{ color: '#1677ff' }}
            />
          </Col>
          <Col span={4}>
            <Statistic
              title="严重"
              value={byRisk.critical || 0}
              valueStyle={{ color: '#ff4d4f' }}
            />
          </Col>
          <Col span={4}>
            <Statistic
              title="高危"
              value={byRisk.high || 0}
              valueStyle={{ color: '#fa8c16' }}
            />
          </Col>
          <Col span={4}>
            <Statistic
              title="中危"
              value={byRisk.medium || 0}
              valueStyle={{ color: '#faad14' }}
            />
          </Col>
          <Col span={4}>
            <Statistic
              title="低危"
              value={byRisk.low || 0}
              valueStyle={{ color: '#52c41a' }}
            />
          </Col>
          <Col span={4}>
            <Statistic
              title="提示"
              value={byRisk.info || 0}
              valueStyle={{ color: '#1890ff' }}
            />
          </Col>
        </Row>
      </Card>

      <Card title="变更列表">
        <Space style={{ marginBottom: 16 }} wrap>
          <Select
            placeholder="选择设备"
            value={filters.device_id}
            onChange={(v) => setFilters({ ...filters, device_id: v })}
            style={{ width: 200 }}
            allowClear
            showSearch
            optionFilterProp="label"
          >
            {devices.map((d) => (
              <Option key={d.id} value={d.id} label={d.name}>
                {d.name}
              </Option>
            ))}
          </Select>
          <Select
            placeholder="风险等级"
            value={filters.risk_level}
            onChange={(v) => setFilters({ ...filters, risk_level: v })}
            style={{ width: 140 }}
            allowClear
          >
            <Option value="critical">严重</Option>
            <Option value="high">高危</Option>
            <Option value="medium">中危</Option>
            <Option value="low">低危</Option>
            <Option value="info">提示</Option>
          </Select>
          <Select
            placeholder="模块"
            value={filters.module}
            onChange={(v) => setFilters({ ...filters, module: v })}
            style={{ width: 140 }}
            allowClear
          >
            <Option value="interface">接口</Option>
            <Option value="routing">路由</Option>
            <Option value="security">安全</Option>
            <Option value="acl">ACL</Option>
            <Option value="nat">NAT</Option>
            <Option value="vpn">VPN</Option>
            <Option value="system">系统</Option>
            <Option value="user">用户</Option>
          </Select>
          <Select
            placeholder="变更类型"
            value={filters.change_type}
            onChange={(v) => setFilters({ ...filters, change_type: v })}
            style={{ width: 120 }}
            allowClear
          >
            <Option value="added">新增</Option>
            <Option value="modified">修改</Option>
            <Option value="deleted">删除</Option>
          </Select>
          <Select
            placeholder="是否未授权"
            value={filters.is_unauthorized}
            onChange={(v) => setFilters({ ...filters, is_unauthorized: v })}
            style={{ width: 140 }}
            allowClear
          >
            <Option value={true}>是</Option>
            <Option value={false}>否</Option>
          </Select>
          <Button type="primary" onClick={handleSearch}>查询</Button>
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
    </Space>
  );
};

export default ChangesPage;
