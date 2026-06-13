import React, { useEffect, useState } from 'react';
import {
  Table,
  Card,
  Input,
  Select,
  Button,
  Space,
  Tag,
  Modal,
  Form,
  Input as AntInput,
  DatePicker,
  message,
  Row,
  Col,
  Descriptions,
  Alert,
  App,
} from 'antd';
import {
  PlusOutlined,
  SearchOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  RollbackOutlined,
} from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import dayjs from 'dayjs';
import {
  ticketApi,
  Ticket,
  TicketCreate,
  TicketUpdate,
  TicketListResponse,
} from '@/services/ticket';
import { deviceApi } from '@/services/device';
import { snapshotApi } from '@/services/snapshot';
import { useAuthStore } from '@/stores/auth';

const { Option } = Select;
const { TextArea } = AntInput;

const TicketsPage: React.FC = () => {
  const navigate = useNavigate();
  const user = useAuthStore((s) => s.user);
  const { message: msgApi, modal } = App.useApp();
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<Ticket[]>([]);
  const [total, setTotal] = useState(0);
  const [pagination, setPagination] = useState({ current: 1, pageSize: 20 });
  const [filters, setFilters] = useState({
    search: '',
    ticket_type: undefined,
    status: undefined,
    priority: undefined,
    device_id: undefined,
  });
  const [devices, setDevices] = useState<any[]>([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [form] = Form.useForm();

  const canCreate = user?.role !== 'viewer';
  const canApprove = user?.role === 'admin' || user?.role === 'manager';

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
      const res = await ticketApi.list({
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

  const handleSearch = () => {
    setPagination({ ...pagination, current: 1 });
    loadData();
  };

  const statusColor = (status: string) => {
    const colors: Record<string, string> = {
      pending_approval: 'orange',
      approved: 'blue',
      rejected: 'default',
      in_progress: 'processing',
      completed: 'green',
      failed: 'red',
      escalated: 'red',
      closed: 'default',
    };
    return colors[status] || 'default';
  };

  const statusText = (s: string) => {
    const texts: Record<string, string> = {
      pending_approval: '待审批',
      approved: '已批准',
      rejected: '已拒绝',
      in_progress: '执行中',
      completed: '已完成',
      failed: '失败',
      escalated: '已升级',
      closed: '已关闭',
    };
    return texts[s] || s;
  };

  const priorityColor = (p: string) => {
    const colors: Record<string, string> = {
      P0: 'red',
      P1: 'orange',
      P2: 'gold',
      P3: 'blue',
    };
    return colors[p] || 'default';
  };

  const typeText = (t: string) => {
    const texts: Record<string, string> = {
      rollback: '恢复工单',
      compliance: '合规审查',
      review: '变更审查',
      incident: '事件工单',
    };
    return texts[t] || t;
  };

  const columns = [
    {
      title: '工单号',
      dataIndex: 'ticket_no',
      key: 'ticket_no',
      width: 180,
      render: (no: string, record: Ticket) => (
        <a onClick={() => navigate(`/tickets/${record.id}`)}>{no}</a>
      ),
    },
    {
      title: '类型',
      dataIndex: 'ticket_type',
      key: 'ticket_type',
      width: 100,
      render: (t: string) => <Tag>{typeText(t)}</Tag>,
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
      width: 80,
      render: (p: string) => <Tag color={priorityColor(p)}>{p}</Tag>,
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 100,
      render: (s: string) => <Tag color={statusColor(s)}>{statusText(s)}</Tag>,
    },
    {
      title: '设备',
      dataIndex: 'device_id',
      key: 'device_id',
      width: 100,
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
      title: '升级次数',
      dataIndex: 'escalation_count',
      key: 'escalation_count',
      width: 90,
      render: (n: number) =>
        n > 0 ? <Tag color="red">已升级 {n} 次</Tag> : <span style={{ color: 'rgba(0,0,0,0.45)' }}>0</span>,
    },
    {
      title: '截止时间',
      dataIndex: 'deadline',
      key: 'deadline',
      width: 160,
      render: (t: string) => {
        if (!t) return '-';
        const isOverdue = dayjs(t).isBefore(dayjs());
        return (
          <span style={{ color: isOverdue ? '#ff4d4f' : undefined }}>
            {dayjs(t).format('MM-DD HH:mm')}
            {isOverdue && ' (已超期)'}
          </span>
        );
      },
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created_at',
      width: 160,
      render: (t: string) => dayjs(t).format('MM-DD HH:mm'),
    },
    {
      title: '操作',
      key: 'actions',
      width: 200,
      render: (_: any, record: Ticket) => (
        <Space size="small">
          <a onClick={() => navigate(`/tickets/${record.id}`)}>详情</a>
          {canApprove && record.status === 'pending_approval' && (
            <>
              <a onClick={() => handleApprove(record.id)}>
                <CheckCircleOutlined style={{ color: '#52c41a' }} /> 通过
              </a>
              <a onClick={() => handleReject(record.id)}>
                <CloseCircleOutlined style={{ color: '#ff4d4f' }} /> 拒绝
              </a>
            </>
          )}
          {record.status === 'approved' && record.ticket_type === 'rollback' && canCreate && (
            <a onClick={() => handleRollback(record.id)}>
              <RollbackOutlined /> 执行回滚
            </a>
          )}
        </Space>
      ),
    },
  ];

  const handleApprove = async (id: number) => {
    modal.confirm({
      title: '确认审批通过?',
      content: '此操作将标记工单为已批准状态',
      onOk: async () => {
        await ticketApi.approve(id, { action: 'approved' });
        msgApi.success('审批通过');
        loadData();
      },
    });
  };

  const handleReject = async (id: number) => {
    modal.confirm({
      title: '确认拒绝?',
      content: '请提供拒绝原因',
      onOk: async () => {
        await ticketApi.approve(id, { action: 'rejected', comment: '拒绝' });
        msgApi.success('已拒绝');
        loadData();
      },
    });
  };

  const handleRollback = async (id: number) => {
    modal.confirm({
      title: '确认执行回滚?',
      content: '此操作将立即对设备执行配置回滚，请谨慎操作',
      okButtonProps: { danger: true },
      onOk: async () => {
        const res = await ticketApi.rollback(id);
        if (res.success) {
          msgApi.success(res.message || '回滚执行成功');
        } else {
          msgApi.error(res.error || '回滚执行失败');
        }
        loadData();
      },
    });
  };

  const handleCreate = () => {
    form.resetFields();
    setModalOpen(true);
  };

  const handleSubmit = async () => {
    try {
      const values = await form.validateFields();
      await ticketApi.create({
        ...values,
        deadline: values.deadline ? values.deadline.toISOString() : undefined,
      } as TicketCreate);
      msgApi.success('创建成功');
      setModalOpen(false);
      loadData();
    } catch (e) {
      // handled
    }
  };

  return (
    <Card
      title="工单管理"
      extra={
        canCreate && (
          <Button type="primary" icon={<PlusOutlined />} onClick={handleCreate}>
            新建工单
          </Button>
        )
      }
    >
      <Space style={{ marginBottom: 16 }} wrap>
        <Input
          placeholder="搜索工单号/标题"
          prefix={<SearchOutlined />}
          value={filters.search}
          onChange={(e) => setFilters({ ...filters, search: e.target.value })}
          onPressEnter={handleSearch}
          style={{ width: 240 }}
          allowClear
        />
        <Select
          placeholder="工单类型"
          value={filters.ticket_type}
          onChange={(v) => setFilters({ ...filters, ticket_type: v })}
          style={{ width: 140 }}
          allowClear
        >
          <Option value="rollback">恢复工单</Option>
          <Option value="compliance">合规审查</Option>
          <Option value="review">变更审查</Option>
          <Option value="incident">事件工单</Option>
        </Select>
        <Select
          placeholder="状态"
          value={filters.status}
          onChange={(v) => setFilters({ ...filters, status: v })}
          style={{ width: 140 }}
          allowClear
        >
          <Option value="pending_approval">待审批</Option>
          <Option value="approved">已批准</Option>
          <Option value="in_progress">执行中</Option>
          <Option value="completed">已完成</Option>
          <Option value="failed">失败</Option>
          <Option value="escalated">已升级</Option>
        </Select>
        <Select
          placeholder="优先级"
          value={filters.priority}
          onChange={(v) => setFilters({ ...filters, priority: v })}
          style={{ width: 120 }}
          allowClear
        >
          <Option value="P0">P0</Option>
          <Option value="P1">P1</Option>
          <Option value="P2">P2</Option>
          <Option value="P3">P3</Option>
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

      <Modal
        title="新建工单"
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={handleSubmit}
        width={640}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <Form.Item name="title" label="标题" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="device_id" label="关联设备" rules={[{ required: true }]}>
                <Select showSearch optionFilterProp="label">
                  {devices.map((d) => (
                    <Option key={d.id} value={d.id} label={d.name}>
                      {d.name}
                    </Option>
                  ))}
                </Select>
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="ticket_type" label="类型" rules={[{ required: true }]}>
                <Select defaultValue="rollback">
                  <Option value="rollback">恢复工单</Option>
                  <Option value="compliance">合规审查</Option>
                  <Option value="review">变更审查</Option>
                  <Option value="incident">事件工单</Option>
                </Select>
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="priority" label="优先级" rules={[{ required: true }]}>
                <Select defaultValue="P2">
                  <Option value="P0">P0 - 紧急</Option>
                  <Option value="P1">P1 - 高</Option>
                  <Option value="P2">P2 - 中</Option>
                  <Option value="P3">P3 - 低</Option>
                </Select>
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="deadline" label="截止时间">
                <DatePicker showTime style={{ width: '100%' }} />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="description" label="描述">
            <TextArea rows={4} />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  );
};

export default TicketsPage;
