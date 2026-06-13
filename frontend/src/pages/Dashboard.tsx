import React, { useEffect, useState } from 'react';
import { Row, Col, Card, Statistic, Table, Tag, Spin } from 'antd';
import {
  DashboardOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  WarningOutlined,
  DiffOutlined,
  FileTextOutlined,
  AlertOutlined,
} from '@ant-design/icons';
import { Line, Column, Pie } from '@ant-design/charts';
import dayjs from 'dayjs';
import { dashboardApi } from '@/services/auth';
import { deviceApi, DeviceStats } from '@/services/device';
import { ticketApi } from '@/services/ticket';
import { snapshotApi } from '@/services/snapshot';

const DashboardPage: React.FC = () => {
  const [loading, setLoading] = useState(true);
  const [stats, setStats] = useState<any>({});
  const [deviceStats, setDeviceStats] = useState<DeviceStats | null>(null);
  const [ticketStats, setTicketStats] = useState<any>({});
  const [recentChanges, setRecentChanges] = useState<any[]>([]);
  const [pendingTickets, setPendingTickets] = useState<any[]>([]);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      const [s, ds, ts, changes, tickets] = await Promise.all([
        dashboardApi.getStats().catch(() => ({})),
        deviceApi.getStats().catch(() => null),
        ticketApi.getStats().catch(() => ({})),
        snapshotApi.listChanges({ limit: 10 }).catch(() => ({ items: [] })),
        ticketApi
          .list({ status: 'pending_approval', limit: 5 })
          .catch(() => ({ items: [] })),
      ]);
      setStats(s);
      setDeviceStats(ds);
      setTicketStats(ts);
      setRecentChanges(changes.items || []);
      setPendingTickets(tickets.items || []);
    } finally {
      setLoading(false);
    }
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

  const deviceTypeData = deviceStats?.by_type
    ? Object.entries(deviceStats.by_type).map(([type, value]) => ({
        type,
        value,
      }))
    : [];

  const trendData = Array.from({ length: 7 }, (_, i) => ({
    date: dayjs().subtract(6 - i, 'day').format('MM-DD'),
    变更数: Math.floor(Math.random() * 50) + 10,
    漂移设备: Math.floor(Math.random() * 20) + 5,
  }));

  const changeColumns = [
    {
      title: '设备',
      dataIndex: 'device_id',
      key: 'device_id',
    },
    {
      title: '风险',
      dataIndex: 'risk_level',
      key: 'risk_level',
      render: (level: string) => <Tag color={riskColor(level)}>{level.toUpperCase()}</Tag>,
    },
    {
      title: '类型',
      dataIndex: 'change_type',
      key: 'change_type',
    },
    {
      title: '模块',
      dataIndex: 'module',
      key: 'module',
    },
    {
      title: '时间',
      dataIndex: 'detected_at',
      key: 'detected_at',
      render: (t: string) => dayjs(t).format('MM-DD HH:mm'),
    },
  ];

  const ticketColumns = [
    {
      title: '工单号',
      dataIndex: 'ticket_no',
      key: 'ticket_no',
    },
    {
      title: '标题',
      dataIndex: 'title',
      key: 'title',
      ellipsis: true,
    },
    {
      title: '优先级',
      dataIndex: 'priority',
      key: 'priority',
      render: (p: string) => <Tag color={p === 'P0' ? 'red' : p === 'P1' ? 'orange' : 'blue'}>{p}</Tag>,
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (t: string) => dayjs(t).format('MM-DD HH:mm'),
    },
  ];

  if (loading) {
    return (
      <div style={{ textAlign: 'center', padding: 100 }}>
        <Spin size="large" />
      </div>
    );
  }

  return (
    <div>
      <Row gutter={[16, 16]}>
        <Col span={6}>
          <Card>
            <Statistic
              title="设备总数"
              value={stats.total_devices || 0}
              prefix={<DashboardOutlined />}
              valueStyle={{ color: '#1677ff' }}
            />
            <div style={{ marginTop: 8, color: 'rgba(0,0,0,0.45)' }}>
              在线 <span style={{ color: '#52c41a' }}>{stats.online_devices || 0}</span> · 离线{' '}
              <span style={{ color: '#ff4d4f' }}>{stats.offline_devices || 0}</span>
            </div>
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic
              title="今日变更"
              value={stats.today_changes || 0}
              prefix={<DiffOutlined />}
              valueStyle={{ color: '#fa8c16' }}
            />
            <div style={{ marginTop: 8, color: 'rgba(0,0,0,0.45)' }}>
              严重 <span style={{ color: '#ff4d4f' }}>{stats.critical_changes || 0}</span> 处
            </div>
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic
              title="待处理工单"
              value={stats.pending_tickets || 0}
              prefix={<FileTextOutlined />}
              valueStyle={{ color: '#722ed1' }}
            />
            <div style={{ marginTop: 8, color: 'rgba(0,0,0,0.45)' }}>
              回滚失败 <span style={{ color: '#ff4d4f' }}>{stats.failed_rollbacks || 0}</span>
            </div>
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic
              title="平均健康分"
              value={stats.avg_health_score || 0}
              precision={1}
              prefix={<AlertOutlined />}
              valueStyle={{ color: '#52c41a' }}
              suffix="/ 100"
            />
            <div style={{ marginTop: 8, color: 'rgba(0,0,0,0.45)' }}>
              回滚成功率 <span style={{ color: '#52c41a' }}>{stats.rollback_success_rate || 0}%</span>
            </div>
          </Card>
        </Col>

        <Col span={16}>
          <Card title="配置变更趋势">
            <Line
              data={trendData}
              xField="date"
              yField={['变更数', '漂移设备']}
              height={280}
              point={{ size: 5, shape: 'diamond' }}
              smooth
            />
          </Card>
        </Col>
        <Col span={8}>
          <Card title="设备类型分布">
            <Pie
              data={deviceTypeData}
              angleField="value"
              colorField="type"
              radius={0.8}
              height={280}
              legend={{ position: 'bottom' }}
            />
          </Card>
        </Col>

        <Col span={12}>
          <Card title="最近配置变更">
            <Table
              dataSource={recentChanges}
              columns={changeColumns}
              rowKey="id"
              size="small"
              pagination={false}
            />
          </Card>
        </Col>
        <Col span={12}>
          <Card title="待审批工单">
            <Table
              dataSource={pendingTickets}
              columns={ticketColumns}
              rowKey="id"
              size="small"
              pagination={false}
            />
          </Card>
        </Col>
      </Row>
    </div>
  );
};

export default DashboardPage;
