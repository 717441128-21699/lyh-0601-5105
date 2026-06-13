import React, { useEffect, useState } from 'react';
import {
  Table,
  Card,
  Input,
  DatePicker,
  Button,
  Space,
  Tag,
  Select,
  App,
} from 'antd';
import { SearchOutlined, DownloadOutlined, ExportOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { snapshotApi, Snapshot } from '@/services/snapshot';
import { deviceApi, Device } from '@/services/device';

const { RangePicker } = DatePicker;

const ConfigHistoryPage: React.FC = () => {
  const { message } = App.useApp();
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<Snapshot[]>([]);
  const [total, setTotal] = useState(0);
  const [devices, setDevices] = useState<Device[]>([]);
  const [pagination, setPagination] = useState({ current: 1, pageSize: 20 });
  const [hostname, setHostname] = useState<string>('');
  const [selectedDeviceId, setSelectedDeviceId] = useState<number | undefined>();
  const [dateRange, setDateRange] = useState<[dayjs.Dayjs | null, dayjs.Dayjs | null] | null>(null);

  useEffect(() => {
    loadDevices();
  }, []);

  useEffect(() => {
    loadData();
  }, [pagination.current, pagination.pageSize]);

  const loadDevices = async () => {
    try {
      const res = await deviceApi.list({ limit: 1000 });
      setDevices(res.items);
    } catch (e) {
      // ignore
    }
  };

  const loadData = async () => {
    setLoading(true);
    try {
      const params: Record<string, any> = {
        skip: (pagination.current - 1) * pagination.pageSize,
        limit: pagination.pageSize,
      };
      if (hostname) params.hostname = hostname;
      if (selectedDeviceId) params.device_id = selectedDeviceId;
      if (dateRange && dateRange[0]) params.start_date = dateRange[0].startOf('day').toISOString();
      if (dateRange && dateRange[1]) params.end_date = dateRange[1].endOf('day').toISOString();

      const res = await snapshotApi.list(params);
      setData(res.items);
      setTotal(res.total);
    } finally {
      setLoading(false);
    }
  };

  const handleSearch = () => {
    setPagination({ ...pagination, current: 1 });
    loadData();
  };

  const handleReset = () => {
    setHostname('');
    setSelectedDeviceId(undefined);
    setDateRange(null);
    setPagination({ ...pagination, current: 1 });
    setTimeout(loadData, 100);
  };

  const handleExportHistory = () => {
    if (!selectedDeviceId) {
      message.warning('请先选择一个设备再导出');
      return;
    }
    let url = `/api/v1/snapshots/history/export?device_id=${selectedDeviceId}`;
    if (dateRange && dateRange[0]) url += `&start_date=${dateRange[0].startOf('day').toISOString()}`;
    if (dateRange && dateRange[1]) url += `&end_date=${dateRange[1].endOf('day').toISOString()}`;
    window.open(url, '_blank');
  };

  const columns = [
    {
      title: '快照ID',
      dataIndex: 'id',
      key: 'id',
      width: 80,
    },
    {
      title: '设备ID',
      dataIndex: 'device_id',
      key: 'device_id',
      width: 80,
    },
    {
      title: '版本号',
      dataIndex: 'version',
      key: 'version',
      width: 160,
    },
    {
      title: '配置哈希',
      dataIndex: 'config_hash',
      key: 'config_hash',
      width: 180,
      render: (hash: string) => (
        <span style={{ fontFamily: 'monospace', fontSize: 12 }}>{hash?.substring(0, 16)}...</span>
      ),
    },
    {
      title: '大小',
      dataIndex: 'config_size',
      key: 'config_size',
      width: 100,
      render: (size: number) => size ? `${(size / 1024).toFixed(1)} KB` : '-',
    },
    {
      title: '行数',
      dataIndex: 'line_count',
      key: 'line_count',
      width: 80,
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 80,
      render: (s: string) => (
        <Tag color={s === 'success' ? 'green' : s === 'failed' ? 'red' : 'blue'}>
          {s === 'success' ? '成功' : s === 'failed' ? '失败' : '待处理'}
        </Tag>
      ),
    },
    {
      title: '采集时间',
      dataIndex: 'collected_at',
      key: 'collected_at',
      width: 160,
      render: (t: string) => dayjs(t).format('YYYY-MM-DD HH:mm:ss'),
    },
    {
      title: '采集方式',
      dataIndex: 'collected_by',
      key: 'collected_by',
      width: 100,
    },
    {
      title: '操作',
      key: 'actions',
      width: 120,
      render: (_: any, record: Snapshot) => (
        <Space>
          <a onClick={() => window.open(`/api/v1/snapshots/${record.id}/export`, '_blank')}>
            导出
          </a>
        </Space>
      ),
    },
  ];

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Card title="配置历史查询">
        <Space style={{ marginBottom: 16 }} wrap>
          <Input
            placeholder="按设备名称搜索"
            prefix={<SearchOutlined />}
            value={hostname}
            onChange={(e) => setHostname(e.target.value)}
            onPressEnter={handleSearch}
            style={{ width: 240 }}
            allowClear
          />
          <Select
            placeholder="选择设备"
            value={selectedDeviceId}
            onChange={(v) => setSelectedDeviceId(v)}
            style={{ width: 240 }}
            allowClear
            showSearch
            filterOption={(input, option) =>
              (option?.label as string)?.toLowerCase().includes(input.toLowerCase())
            }
            options={devices.map((d) => ({
              label: `${d.hostname} (${d.ip_address})`,
              value: d.id,
            }))}
          />
          <RangePicker
            value={dateRange}
            onChange={(dates) => setDateRange(dates)}
            style={{ width: 280 }}
          />
          <Button type="primary" onClick={handleSearch}>
            查询
          </Button>
          <Button onClick={handleReset}>重置</Button>
          <Button icon={<ExportOutlined />} onClick={handleExportHistory}>
            导出配置历史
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
    </Space>
  );
};

export default ConfigHistoryPage;
