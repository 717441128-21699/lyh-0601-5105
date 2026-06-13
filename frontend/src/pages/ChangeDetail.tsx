import React, { useEffect, useState } from 'react';
import { Card, Descriptions, Tag, Button, Space, Alert, Row, Col, Divider } from 'antd';
import { ArrowLeftOutlined } from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import dayjs from 'dayjs';
import { snapshotApi, Change } from '@/services/snapshot';

const ChangeDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const changeId = parseInt(id || '0');
  const [change, setChange] = useState<Change | null>(null);

  useEffect(() => {
    if (changeId) {
      loadChange();
    }
  }, [changeId]);

  const loadChange = async () => {
    const c = await snapshotApi.getChange(changeId);
    setChange(c);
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

  if (!change) return <Card loading />;

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Card>
        <Space>
          <Button icon={<ArrowLeftOutlined />} onClick={() => navigate(-1)}>
            返回
          </Button>
          <span style={{ fontSize: 16, fontWeight: 600 }}>变更详情 #{change.id}</span>
          <Tag color={riskColor(change.risk_level)}>风险: {change.risk_level.toUpperCase()}</Tag>
          <Tag color={change.is_unauthorized ? 'red' : 'green'}>
            {change.is_unauthorized ? '未授权' : '已授权'}
          </Tag>
        </Space>
      </Card>

      <Card title="基本信息">
        <Descriptions bordered column={2}>
          <Descriptions.Item label="变更类型">{change.change_type.toUpperCase()}</Descriptions.Item>
          <Descriptions.Item label="模块">{change.module}</Descriptions.Item>
          <Descriptions.Item label="风险分数">{change.risk_score}</Descriptions.Item>
          <Descriptions.Item label="检测时间">{dayjs(change.detected_at).format('YYYY-MM-DD HH:mm:ss')}</Descriptions.Item>
          <Descriptions.Item label="旧快照ID">{change.old_snapshot_id || '-'}</Descriptions.Item>
          <Descriptions.Item label="新快照ID">{change.new_snapshot_id}</Descriptions.Item>
          <Descriptions.Item label="旧行号">{change.line_number_old || '-'}</Descriptions.Item>
          <Descriptions.Item label="新行号">{change.line_number_new || '-'}</Descriptions.Item>
          <Descriptions.Item label="关联工单">
            {change.ticket_id ? (
              <a onClick={() => navigate(`/tickets/${change.ticket_id}`)}>
                工单 #{change.ticket_id}
              </a>
            ) : (
              '-'
            )}
          </Descriptions.Item>
          <Descriptions.Item label="设备ID">
            <a onClick={() => navigate(`/devices/${change.device_id}`)}>
              设备 #{change.device_id}
            </a>
          </Descriptions.Item>
        </Descriptions>
      </Card>

      {change.matched_patterns.length > 0 && (
        <Alert
          type="warning"
          showIcon
          message="匹配的风险规则"
          description={
            <ul style={{ margin: 0, paddingLeft: 20 }}>
              {change.matched_patterns.map((p, i) => (
                <li key={i}>{p}</li>
              ))}
            </ul>
          }
        />
      )}

      <Card title="配置内容">
        <Row gutter={16}>
          {change.old_content && (
            <Col span={12}>
              <div style={{ marginBottom: 8, fontWeight: 600, color: '#ff4d4f' }}>变更前:</div>
              <div
                className="diff-line-deleted"
                style={{
                  fontFamily: 'monospace',
                  fontSize: 13,
                  padding: 16,
                  whiteSpace: 'pre-wrap',
                  wordBreak: 'break-all',
                }}
              >
                {change.old_content}
              </div>
            </Col>
          )}
          {change.new_content && (
            <Col span={12}>
              <div style={{ marginBottom: 8, fontWeight: 600, color: '#52c41a' }}>变更后:</div>
              <div
                className="diff-line-added"
                style={{
                  fontFamily: 'monospace',
                  fontSize: 13,
                  padding: 16,
                  whiteSpace: 'pre-wrap',
                  wordBreak: 'break-all',
                }}
              >
                {change.new_content}
              </div>
            </Col>
          )}
        </Row>
      </Card>

      {(change.context_before.length > 0 || change.context_after.length > 0) && (
        <Card title="上下文">
          <Descriptions column={1}>
            {change.context_before.length > 0 && (
              <Descriptions.Item label="上下文前">
                <pre style={{ fontFamily: 'monospace', margin: 0 }}>
                  {change.context_before.join('\n')}
                </pre>
              </Descriptions.Item>
            )}
            {change.context_after.length > 0 && (
              <Descriptions.Item label="上下文后">
                <pre style={{ fontFamily: 'monospace', margin: 0 }}>
                  {change.context_after.join('\n')}
                </pre>
              </Descriptions.Item>
            )}
          </Descriptions>
        </Card>
      )}
    </Space>
  );
};

export default ChangeDetailPage;
