import React, { useEffect, useState } from 'react';
import {
  Tabs,
  Table,
  Card,
  Input,
  Select,
  Button,
  Space,
  Tag,
  Descriptions,
  Row,
  Col,
  Alert,
} from 'antd';
import { SearchOutlined } from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import dayjs from 'dayjs';
import { deviceApi, Device } from '@/services/device';
import { snapshotApi, Snapshot, Change, ConfigDiff, DiffLine } from '@/services/snapshot';

const { Option } = Select;

const DeviceDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const deviceId = parseInt(id || '0');

  const [device, setDevice] = useState<Device | null>(null);
  const [snapshots, setSnapshots] = useState<Snapshot[]>([]);
  const [changes, setChanges] = useState<Change[]>([]);
  const [changesTotal, setChangesTotal] = useState(0);
  const [snapshotsTotal, setSnapshotsTotal] = useState(0);
  const [diffData, setDiffData] = useState<ConfigDiff | null>(null);
  const [selectedSnapshot, setSelectedSnapshot] = useState<Snapshot | null>(null);
  const [changeFilters, setChangeFilters] = useState({
    risk_level: undefined,
    change_type: undefined,
    module: undefined,
  });

  useEffect(() => {
    if (deviceId) {
      loadDevice();
      loadSnapshots();
      loadChanges();
    }
  }, [deviceId]);

  const loadDevice = async () => {
    const d = await deviceApi.get(deviceId);
    setDevice(d);
  };

  const loadSnapshots = async () => {
    const res = await snapshotApi.list({ device_id: deviceId, limit: 50 });
    setSnapshots(res.items);
    setSnapshotsTotal(res.total);
  };

  const loadChanges = async () => {
    const res = await snapshotApi.listChanges({
      device_id: deviceId,
      limit: 50,
      ...changeFilters,
    });
    setChanges(res.items);
    setChangesTotal(res.total);
  };

  const viewDiff = async (snapshot: Snapshot) => {
    setSelectedSnapshot(snapshot);
    const diff = await snapshotApi.getDiff(snapshot.id);
    setDiffData(diff);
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

  const renderDiffLine = (line: DiffLine, idx: number) => {
    const cls =
      line.change_type === 'added'
        ? 'diff-line-added'
        : line.change_type === 'deleted'
        ? 'diff-line-deleted'
        : 'diff-line-modified';
    const prefix = line.change_type === 'added' ? '+' : line.change_type === 'deleted' ? '-' : '~';
    const content = line.new_content || line.old_content || '';
    return (
      <div key={idx} className={cls} style={{ fontFamily: 'monospace', padding: '2px 4px', margin: '1px 0' }}>
        <span style={{ opacity: 0.5, marginRight: 8 }}>
          {line.line_number_old || line.line_number_new}
        </span>
        <span style={{ fontWeight: 600 }}>{prefix} </span>
        {content}
      </div>
    );
  };

  const snapshotColumns = [
    {
      title: '版本',
      dataIndex: 'version',
      key: 'version',
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      render: (s: string) => (
        <Tag color={s === 'success' ? 'green' : 'red'}>{s.toUpperCase()}</Tag>
      ),
    },
    {
      title: '配置大小',
      dataIndex: 'config_size',
      key: 'config_size',
      render: (s: number) => (s ? `${(s / 1024).toFixed(2)} KB` : '-'),
    },
    {
      title: '行数',
      dataIndex: 'line_count',
      key: 'line_count',
    },
    {
      title: '采集时间',
      dataIndex: 'collected_at',
      key: 'collected_at',
      render: (t: string) => dayjs(t).format('YYYY-MM-DD HH:mm:ss'),
    },
    {
      title: '操作',
      key: 'actions',
      render: (_: any, record: Snapshot) => (
        <a onClick={() => viewDiff(record)}>查看差异</a>
      ),
    },
  ];

  const changeColumns = [
    {
      title: '类型',
      dataIndex: 'change_type',
      key: 'change_type',
      render: (t: string) => {
        const colors: Record<string, string> = { added: 'green', deleted: 'red', modified: 'gold' };
        return <Tag color={colors[t]}>{t.toUpperCase()}</Tag>;
      },
    },
    {
      title: '风险',
      dataIndex: 'risk_level',
      key: 'risk_level',
      render: (l: string) => <Tag color={riskColor(l)}>{l.toUpperCase()}</Tag>,
    },
    {
      title: '模块',
      dataIndex: 'module',
      key: 'module',
    },
    {
      title: '内容',
      key: 'content',
      render: (_: any, record: Change) => {
        const c = record.new_content || record.old_content || '';
        return <span style={{ fontFamily: 'monospace' }}>{c.slice(0, 80)}{c.length > 80 ? '...' : ''}</span>;
      },
    },
    {
      title: '检测时间',
      dataIndex: 'detected_at',
      key: 'detected_at',
      render: (t: string) => dayjs(t).format('MM-DD HH:mm'),
    },
    {
      title: '工单',
      dataIndex: 'ticket_id',
      key: 'ticket_id',
      render: (tid: number | null) =>
        tid ? (
          <a onClick={() => navigate(`/tickets/${tid}`)}>查看</a>
        ) : (
          <span style={{ color: 'rgba(0,0,0,0.3)' }}>-</span>
        ),
    },
  ];

  if (!device) return <Card loading />;

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Card>
        <Descriptions
          title={
            <Space>
              <Button onClick={() => navigate(-1)}>返回</Button>
              <span style={{ fontSize: 16, fontWeight: 600 }}>{device.hostname}</span>
              <Tag color={device.status === 'online' ? 'green' : 'red'}>{device.status.toUpperCase()}</Tag>
            </Space>
          }
          bordered
          column={3}
        >
          <Descriptions.Item label="IP地址">{device.ip_address}</Descriptions.Item>
          <Descriptions.Item label="设备类型">{device.device_type}</Descriptions.Item>
          <Descriptions.Item label="重要性">
            <Tag color={device.importance === 'critical' ? 'red' : 'orange'}>{device.importance.toUpperCase()}</Tag>
          </Descriptions.Item>
          <Descriptions.Item label="厂商">{device.vendor || '-'}</Descriptions.Item>
          <Descriptions.Item label="型号">{device.model || '-'}</Descriptions.Item>
          <Descriptions.Item label="站点">{device.site || '-'}</Descriptions.Item>
          <Descriptions.Item label="健康评分">
            <span style={{ fontWeight: 600, color: device.health_score >= 80 ? '#52c41a' : '#ff4d4f' }}>
              {device.health_score}/100
            </span>
          </Descriptions.Item>
          <Descriptions.Item label="本月漂移">{device.drift_count_month} 次</Descriptions.Item>
          <Descriptions.Item label="累计漂移">{device.drift_count_total} 次</Descriptions.Item>
          <Descriptions.Item label="最近成功扫描">
            {device.last_successful_scan ? dayjs(device.last_successful_scan).format('YYYY-MM-DD HH:mm') : '-'}
          </Descriptions.Item>
          <Descriptions.Item label="位置">{device.location || '-'}</Descriptions.Item>
          <Descriptions.Item label="描述">{device.description || '-'}</Descriptions.Item>
        </Descriptions>
      </Card>

      <Tabs
        defaultActiveKey="changes"
        items={[
          {
            key: 'changes',
            label: `配置变更 (${changesTotal})`,
            children: (
              <Card>
                <Space style={{ marginBottom: 16 }} wrap>
                  <Select
                    placeholder="风险等级"
                    value={changeFilters.risk_level}
                    onChange={(v) => setChangeFilters({ ...changeFilters, risk_level: v })}
                    style={{ width: 140 }}
                    allowClear
                  >
                    <Option value="critical">严重</Option>
                    <Option value="high">高危</Option>
                    <Option value="medium">中危</Option>
                    <Option value="low">低危</Option>
                  </Select>
                  <Select
                    placeholder="变更类型"
                    value={changeFilters.change_type}
                    onChange={(v) => setChangeFilters({ ...changeFilters, change_type: v })}
                    style={{ width: 140 }}
                    allowClear
                  >
                    <Option value="added">新增</Option>
                    <Option value="modified">修改</Option>
                    <Option value="deleted">删除</Option>
                  </Select>
                  <Button type="primary" onClick={loadChanges}>查询</Button>
                </Space>
                <Table
                  dataSource={changes}
                  columns={changeColumns}
                  rowKey="id"
                  pagination={{ pageSize: 20, total: changesTotal }}
                />
              </Card>
            ),
          },
          {
            key: 'snapshots',
            label: `快照历史 (${snapshotsTotal})`,
            children: (
              <Card>
                <Row gutter={[16, 16]}>
                  <Col span={12}>
                    <Table
                      dataSource={snapshots}
                      columns={snapshotColumns}
                      rowKey="id"
                      size="small"
                      pagination={{ pageSize: 10, total: snapshotsTotal }}
                      onRow={(record) => ({
                        onClick: () => viewDiff(record),
                        style: { cursor: 'pointer' },
                      })}
                    />
                  </Col>
                  <Col span={12}>
                    <Card
                      title={selectedSnapshot ? `差异详情 - ${selectedSnapshot.version}` : '选择快照查看差异'}
                      size="small"
                      style={{ height: '100%' }}
                    >
                      {diffData ? (
                        <div>
                          <Alert
                            message={`共 ${diffData.total_changes} 处变更: 新增 ${diffData.added}, 修改 ${diffData.modified}, 删除 ${diffData.deleted}`}
                            type="info"
                            showIcon
                            style={{ marginBottom: 12 }}
                          />
                          <div style={{ maxHeight: 500, overflow: 'auto' }}>
                            {diffData.lines.map(renderDiffLine)}
                          </div>
                        </div>
                      ) : (
                        <div style={{ color: 'rgba(0,0,0,0.45)', textAlign: 'center', padding: 40 }}>
                          点击左侧快照查看配置差异
                        </div>
                      )}
                    </Card>
                  </Col>
                </Row>
              </Card>
            ),
          },
        ]}
      />
    </Space>
  );
};

export default DeviceDetailPage;
