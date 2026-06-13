import React, { useEffect, useState } from 'react';
import { Table, Card, Select, Button, Space, Tag, Progress, Row, Col, Statistic } from 'antd';
import dayjs from 'dayjs';
import { reportApi, HealthScore } from '@/services/report';
import { deviceApi } from '@/services/device';
import { useNavigate } from 'react-router-dom';

const { Option } = Select;

const HealthScoresPage: React.FC = () => {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<HealthScore[]>([]);
  const [total, setTotal] = useState(0);
  const [pagination, setPagination] = useState({ current: 1, pageSize: 20 });
  const [month, setMonth] = useState<string>(dayjs().format('YYYY-MM'));
  const [devices, setDevices] = useState<any[]>([]);

  const months = Array.from({ length: 6 }, (_, i) =>
    dayjs().subtract(i, 'month').format('YYYY-MM')
  );

  useEffect(() => {
    loadDevices();
  }, []);

  useEffect(() => {
    loadData();
  }, [pagination.current, pagination.pageSize, month]);

  const loadDevices = async () => {
    const res = await deviceApi.list({ limit: 200 });
    setDevices(res.items.map((d) => ({ id: d.id, name: d.hostname })));
  };

  const loadData = async () => {
    setLoading(true);
    try {
      const res = await reportApi.getHealthScores({
        skip: (pagination.current - 1) * pagination.pageSize,
        limit: pagination.pageSize,
        month,
      });
      setData(res.items);
      setTotal(res.total);
    } finally {
      setLoading(false);
    }
  };

  const getDeviceName = (id: number) => {
    const d = devices.find((x) => x.id === id);
    return d ? d.name : `#${id}`;
  };

  const scoreColor = (score: number) => {
    if (score >= 80) return '#52c41a';
    if (score >= 60) return '#faad14';
    return '#ff4d4f';
  };

  const avgScore = data.length > 0
    ? (data.reduce((sum, d) => sum + d.score, 0) / data.length).toFixed(1)
    : 0;

  const needsReviewCount = data.filter((d) => d.needs_review).length;

  const columns = [
    {
      title: '设备',
      dataIndex: 'device_id',
      key: 'device_id',
      render: (id: number) => (
        <a onClick={() => navigate(`/devices/${id}`)}>{getDeviceName(id)}</a>
      ),
    },
    {
      title: '月份',
      dataIndex: 'month',
      key: 'month',
      width: 120,
    },
    {
      title: '健康评分',
      dataIndex: 'score',
      key: 'score',
      width: 200,
      render: (score: number) => (
        <Progress
          percent={score}
          strokeColor={scoreColor(score)}
          showInfo={true}
        />
      ),
      sorter: (a: HealthScore, b: HealthScore) => a.score - b.score,
    },
    {
      title: '漂移次数',
      dataIndex: 'drift_count',
      key: 'drift_count',
      width: 100,
    },
    {
      title: '漂移率',
      dataIndex: 'drift_rate',
      key: 'drift_rate',
      width: 120,
      render: (r: number) => (
        <span style={{ color: r > 10 ? '#ff4d4f' : undefined, fontWeight: 600 }}>
          {r.toFixed(2)}%
        </span>
      ),
    },
    {
      title: '回滚成功率',
      dataIndex: 'rollback_success_rate',
      key: 'rollback_success_rate',
      width: 120,
      render: (r: number) => `${r.toFixed(1)}%`,
    },
    {
      title: '平均恢复时长',
      dataIndex: 'avg_recovery_seconds',
      key: 'avg_recovery_seconds',
      width: 130,
      render: (s: number) => (s > 0 ? `${s}秒` : '-'),
    },
    {
      title: '严重变更',
      dataIndex: 'critical_risk_count',
      key: 'critical_risk_count',
      width: 100,
      render: (c: number) => (c > 0 ? <Tag color="red">{c}</Tag> : c),
    },
    {
      title: '状态',
      dataIndex: 'needs_review',
      key: 'needs_review',
      width: 120,
      render: (needs: boolean, record: HealthScore) =>
        needs ? (
          <Space>
            <Tag color="red">待审查</Tag>
            {record.review_ticket_id && (
              <a onClick={() => navigate(`/tickets/${record.review_ticket_id}`)}>工单</a>
            )}
          </Space>
        ) : (
          <Tag color="green">正常</Tag>
        ),
    },
  ];

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Card>
        <Row gutter={16}>
          <Col span={6}>
            <Statistic
              title="平均健康分"
              value={avgScore}
              suffix="/ 100"
              valueStyle={{ color: scoreColor(parseFloat(avgScore) || 0) }}
            />
          </Col>
          <Col span={6}>
            <Statistic
              title="设备总数"
              value={total}
              valueStyle={{ color: '#1677ff' }}
            />
          </Col>
          <Col span={6}>
            <Statistic
              title="待审查设备"
              value={needsReviewCount}
              valueStyle={{ color: '#ff4d4f' }}
            />
          </Col>
          <Col span={6}>
            <Statistic
              title="统计月份"
              value={month}
              valueStyle={{ color: '#722ed1' }}
            />
          </Col>
        </Row>
      </Card>

      <Card
        title="设备健康评分"
        extra={
          <Select
            value={month}
            onChange={(v) => {
              setMonth(v);
              setPagination({ ...pagination, current: 1 });
            }}
            style={{ width: 160 }}
          >
            {months.map((m) => (
              <Option key={m} value={m}>{m}</Option>
            ))}
          </Select>
        }
      >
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

export default HealthScoresPage;
