import React, { useEffect, useState } from 'react';
import {
  Table,
  Card,
  Select,
  Button,
  Space,
  Tag,
  Row,
  Col,
  Statistic,
} from 'antd';
import { DownloadOutlined, FileExcelOutlined, FilePdfOutlined, PlusOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { reportApi, Report } from '@/services/report';
import { App } from 'antd';

const { Option } = Select;

const ReportsPage: React.FC = () => {
  const { message } = App.useApp();
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<Report[]>([]);
  const [total, setTotal] = useState(0);
  const [pagination, setPagination] = useState({ current: 1, pageSize: 20 });
  const [reportType, setReportType] = useState<string | undefined>();
  const [backupStats, setBackupStats] = useState<any>({});

  useEffect(() => {
    loadData();
    loadBackupStats();
  }, [pagination.current, pagination.pageSize]);

  const loadData = async () => {
    setLoading(true);
    try {
      const res = await reportApi.list({
        skip: (pagination.current - 1) * pagination.pageSize,
        limit: pagination.pageSize,
        report_type: reportType as any,
      });
      setData(res.items);
      setTotal(res.total);
    } finally {
      setLoading(false);
    }
  };

  const loadBackupStats = async () => {
    try {
      const stats = await reportApi.getBackupStats();
      setBackupStats(stats);
    } catch (e) {
      // ignore
    }
  };

  const handleGenerate = async () => {
    try {
      await reportApi.generate({ report_type: 'daily_compliance' });
      message.success('报告已生成');
      loadData();
    } catch (e) {
      // handled
    }
  };

  const handleDownload = (report: Report, format: 'pdf' | 'excel') => {
    window.open(`/api/v1/reports/${report.id}/download?format=${format}`, '_blank');
  };

  const typeText = (t: string) => {
    const texts: Record<string, string> = {
      daily_compliance: '每日合规报告',
      monthly_health: '月度健康报告',
      custom: '自定义报告',
    };
    return texts[t] || t;
  };

  const columns = [
    {
      title: '报告ID',
      dataIndex: 'id',
      key: 'id',
      width: 80,
    },
    {
      title: '标题',
      dataIndex: 'title',
      key: 'title',
    },
    {
      title: '类型',
      dataIndex: 'report_type',
      key: 'report_type',
      width: 140,
      render: (t: string) => <Tag color="blue">{typeText(t)}</Tag>,
    },
    {
      title: '报告日期',
      dataIndex: 'report_date',
      key: 'report_date',
      width: 160,
      render: (t: string) => dayjs(t).format('YYYY-MM-DD'),
    },
    {
      title: '数据摘要',
      key: 'summary',
      render: (_: any, r: Report) => (
        <Space size="small">
          <Tag>设备: {r.summary.total_devices || 0}</Tag>
          <Tag>变更: {r.summary.total_changes || 0}</Tag>
          <Tag color="green">回滚成功率: {r.summary.rollback_success_rate || 0}%</Tag>
        </Space>
      ),
    },
    {
      title: '生成时间',
      dataIndex: 'created_at',
      key: 'created_at',
      width: 160,
      render: (t: string) => dayjs(t).format('YYYY-MM-DD HH:mm'),
    },
    {
      title: '操作',
      key: 'actions',
      width: 200,
      render: (_: any, record: Report) => (
        <Space>
          {record.pdf_path && (
            <Button
              type="link"
              size="small"
              icon={<FilePdfOutlined />}
              onClick={() => handleDownload(record, 'pdf')}
            >
              PDF
            </Button>
          )}
          {record.excel_path && (
            <Button
              type="link"
              size="small"
              icon={<FileExcelOutlined />}
              onClick={() => handleDownload(record, 'excel')}
            >
              Excel
            </Button>
          )}
        </Space>
      ),
    },
  ];

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Card>
        <Row gutter={16}>
          <Col span={6}>
            <Statistic
              title="总报告数"
              value={total}
              valueStyle={{ color: '#1677ff' }}
            />
          </Col>
          <Col span={6}>
            <Statistic
              title="配置快照数"
              value={backupStats.total_snapshots || 0}
              valueStyle={{ color: '#52c41a' }}
            />
          </Col>
          <Col span={6}>
            <Statistic
              title="已归档快照"
              value={backupStats.archived_count || 0}
              valueStyle={{ color: '#fa8c16' }}
            />
          </Col>
          <Col span={6}>
            <Statistic
              title="备份总大小"
              value={backupStats.total_size_formatted || '0 B'}
              valueStyle={{ color: '#722ed1' }}
            />
          </Col>
        </Row>
      </Card>

      <Card
        title="报告列表"
        extra={
          <Space>
            <Select
              placeholder="报告类型"
              value={reportType}
              onChange={(v) => {
                setReportType(v);
                setPagination({ ...pagination, current: 1 });
              }}
              style={{ width: 160 }}
              allowClear
            >
              <Option value="daily_compliance">每日合规报告</Option>
              <Option value="monthly_health">月度健康报告</Option>
            </Select>
            <Button type="primary" icon={<PlusOutlined />} onClick={handleGenerate}>
              生成报告
            </Button>
          </Space>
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

export default ReportsPage;
