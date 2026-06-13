import React, { useEffect, useState } from 'react';
import {
  Card,
  Descriptions,
  Tag,
  Button,
  Space,
  Row,
  Col,
  Divider,
  Alert,
  List,
  Modal,
  Form,
  Input,
  App,
} from 'antd';
import {
  ArrowLeftOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  RollbackOutlined,
} from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import dayjs from 'dayjs';
import { ticketApi, Ticket } from '@/services/ticket';
import { deviceApi, Device } from '@/services/device';
import { snapshotApi, ConfigDiff, DiffLine } from '@/services/snapshot';
import { useAuthStore } from '@/stores/auth';

const { TextArea } = Input;

const TicketDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const user = useAuthStore((s) => s.user);
  const { message: msgApi, modal } = App.useApp();
  const ticketId = parseInt(id || '0');
  const [ticket, setTicket] = useState<Ticket | null>(null);
  const [device, setDevice] = useState<Device | null>(null);
  const [diffData, setDiffData] = useState<ConfigDiff | null>(null);
  const [approvalModalOpen, setApprovalModalOpen] = useState(false);
  const [approvalAction, setApprovalAction] = useState<'approved' | 'rejected'>('approved');
  const [approvalForm] = Form.useForm();

  const canApprove = user?.role === 'admin' || user?.role === 'manager';
  const canOperate = user?.role !== 'viewer';

  useEffect(() => {
    if (ticketId) {
      loadTicket();
    }
  }, [ticketId]);

  const loadTicket = async () => {
    const t = await ticketApi.get(ticketId);
    setTicket(t);
    if (t) {
      const d = await deviceApi.get(t.device_id);
      setDevice(d);
      if (t.snapshot_id) {
        try {
          const diff = await snapshotApi.getDiff(t.snapshot_id);
          setDiffData(diff);
        } catch (e) {
          // ignore
        }
      }
    }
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

  const handleApprove = (action: 'approved' | 'rejected') => {
    setApprovalAction(action);
    approvalForm.resetFields();
    setApprovalModalOpen(true);
  };

  const handleApprovalSubmit = async () => {
    try {
      const values = await approvalForm.validateFields();
      await ticketApi.approve(ticketId, { action: approvalAction, comment: values.comment });
      msgApi.success(approvalAction === 'approved' ? '审批通过' : '已拒绝');
      setApprovalModalOpen(false);
      loadTicket();
    } catch (e) {
      // handled
    }
  };

  const handleRollback = async () => {
    modal.confirm({
      title: '确认执行回滚?',
      content: '此操作将立即对设备执行配置回滚，请谨慎操作',
      okButtonProps: { danger: true },
      onOk: async () => {
        const res = await ticketApi.rollback(ticketId);
        if (res.success) {
          msgApi.success(res.message || '回滚执行成功');
        } else {
          msgApi.error(res.error || '回滚执行失败');
        }
        loadTicket();
      },
    });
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
      <div key={idx} className={cls} style={{ fontFamily: 'monospace', padding: '2px 8px', margin: '1px 0' }}>
        <span style={{ opacity: 0.5, marginRight: 12 }}>
          {line.line_number_old || line.line_number_new}
        </span>
        <span style={{ fontWeight: 600 }}>{prefix} </span>
        {content}
      </div>
    );
  };

  if (!ticket) return <Card loading />;

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Card>
        <Space size="large">
          <Button icon={<ArrowLeftOutlined />} onClick={() => navigate(-1)}>
            返回
          </Button>
          <span style={{ fontSize: 18, fontWeight: 600 }}>{ticket.ticket_no}</span>
          <Tag color={statusColor(ticket.status)} style={{ fontSize: 14, padding: '4px 12px' }}>
            {statusText(ticket.status)}
          </Tag>
          <Tag color={priorityColor(ticket.priority)} style={{ fontSize: 14, padding: '4px 12px' }}>
            优先级 {ticket.priority}
          </Tag>
          {ticket.escalation_count > 0 && (
            <Tag color="red" style={{ fontSize: 14, padding: '4px 12px' }}>
              已升级 {ticket.escalation_count} 次
            </Tag>
          )}
          <Space style={{ marginLeft: 'auto' }}>
            {canApprove && ticket.status === 'pending_approval' && (
              <>
                <Button type="primary" icon={<CheckCircleOutlined />} onClick={() => handleApprove('approved')}>
                  审批通过
                </Button>
                <Button danger icon={<CloseCircleOutlined />} onClick={() => handleApprove('rejected')}>
                  拒绝
                </Button>
              </>
            )}
            {ticket.status === 'approved' && ticket.ticket_type === 'rollback' && canOperate && (
              <Button type="primary" danger icon={<RollbackOutlined />} onClick={handleRollback}>
                执行回滚
              </Button>
            )}
          </Space>
        </Space>
      </Card>

      {ticket.status === 'failed' && ticket.rollback_error && (
        <Alert
          type="error"
          showIcon
          message="回滚执行失败"
          description={ticket.rollback_error}
        />
      )}

      <Row gutter={16}>
        <Col span={16}>
          <Card title="工单详情">
            <Descriptions bordered column={2}>
              <Descriptions.Item label="标题" span={2}>{ticket.title}</Descriptions.Item>
              <Descriptions.Item label="工单类型">{ticket.ticket_type}</Descriptions.Item>
              <Descriptions.Item label="风险等级">{ticket.risk_level?.toUpperCase() || '-'}</Descriptions.Item>
              <Descriptions.Item label="关联设备">
                {device ? (
                  <a onClick={() => navigate(`/devices/${device.id}`)}>
                    {device.hostname} ({device.ip_address})
                  </a>
                ) : (
                  ticket.device_id
                )}
              </Descriptions.Item>
              <Descriptions.Item label="创建时间">
                {dayjs(ticket.created_at).format('YYYY-MM-DD HH:mm:ss')}
              </Descriptions.Item>
              <Descriptions.Item label="截止时间">
                {ticket.deadline ? (
                  <span style={{ color: dayjs(ticket.deadline).isBefore(dayjs()) ? '#ff4d4f' : undefined }}>
                    {dayjs(ticket.deadline).format('YYYY-MM-DD HH:mm:ss')}
                    {dayjs(ticket.deadline).isBefore(dayjs()) && ' (已超期)'}
                  </span>
                ) : (
                  '-'
                )}
              </Descriptions.Item>
              <Descriptions.Item label="创建人 ID">{ticket.creator_id}</Descriptions.Item>
              <Descriptions.Item label="审批人 ID">{ticket.approver_id || '-'}</Descriptions.Item>
              {ticket.rollback_started_at && (
                <Descriptions.Item label="回滚开始">
                  {dayjs(ticket.rollback_started_at).format('YYYY-MM-DD HH:mm:ss')}
                </Descriptions.Item>
              )}
              {ticket.rollback_completed_at && (
                <Descriptions.Item label="回滚完成">
                  {dayjs(ticket.rollback_completed_at).format('YYYY-MM-DD HH:mm:ss')}
                </Descriptions.Item>
              )}
              {ticket.rollback_duration_seconds != null && (
                <Descriptions.Item label="回滚耗时">
                  {ticket.rollback_duration_seconds} 秒
                </Descriptions.Item>
              )}
              {ticket.description && (
                <Descriptions.Item label="描述" span={2}>
                  <pre style={{ margin: 0, whiteSpace: 'pre-wrap' }}>{ticket.description}</pre>
                </Descriptions.Item>
              )}
            </Descriptions>
          </Card>
        </Col>

        <Col span={8}>
          <Card title="审批记录">
            {ticket.approvals.length > 0 ? (
              <List
                dataSource={ticket.approvals}
                renderItem={(a) => (
                  <List.Item>
                    <List.Item.Meta
                      title={
                        <Space>
                          <span>审批人 #{a.approver_id}</span>
                          <Tag color={a.action === 'approved' ? 'green' : 'red'}>
                            {a.action === 'approved' ? '通过' : '拒绝'}
                          </Tag>
                        </Space>
                      }
                      description={
                        <Space direction="vertical" size={4}>
                          <span>{dayjs(a.created_at).format('YYYY-MM-DD HH:mm:ss')}</span>
                          {a.comment && <span>备注: {a.comment}</span>}
                        </Space>
                      }
                    />
                  </List.Item>
                )}
              />
            ) : (
              <div style={{ color: 'rgba(0,0,0,0.45)', textAlign: 'center', padding: 20 }}>
                暂无审批记录
              </div>
            )}
          </Card>
        </Col>
      </Row>

      {diffData && (
        <Card
          title={
            <Space>
              配置差异
              <Tag>新增 {diffData.added}</Tag>
              <Tag>修改 {diffData.modified}</Tag>
              <Tag>删除 {diffData.deleted}</Tag>
            </Space>
          }
        >
          <div style={{ maxHeight: 500, overflow: 'auto', background: '#fafafa', padding: 12, borderRadius: 4 }}>
            {diffData.lines.length > 0 ? (
              diffData.lines.map(renderDiffLine)
            ) : (
              <div style={{ color: 'rgba(0,0,0,0.45)', textAlign: 'center', padding: 40 }}>
                无配置差异
              </div>
            )}
          </div>
        </Card>
      )}

      <Modal
        title={approvalAction === 'approved' ? '审批通过' : '审批拒绝'}
        open={approvalModalOpen}
        onCancel={() => setApprovalModalOpen(false)}
        onOk={handleApprovalSubmit}
        okButtonProps={{ danger: approvalAction === 'rejected' }}
      >
        <Form form={approvalForm} layout="vertical">
          <Form.Item name="comment" label={approvalAction === 'approved' ? '审批意见' : '拒绝原因'}>
            <TextArea rows={4} />
          </Form.Item>
        </Form>
      </Modal>
    </Space>
  );
};

export default TicketDetailPage;
