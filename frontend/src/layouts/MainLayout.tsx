import React from 'react';
import { Layout, Menu, Avatar, Dropdown, Space, Badge } from 'antd';
import {
  DashboardOutlined,
  AppstoreOutlined,
  DiffOutlined,
  FileTextOutlined,
  AuditOutlined,
  HeartOutlined,
  FileSearchOutlined,
  UserOutlined,
  LogoutOutlined,
  BellOutlined,
  HistoryOutlined,
} from '@ant-design/icons';
import { Outlet, useNavigate, useLocation, Link } from 'react-router-dom';
import { useAuthStore } from '@/stores/auth';

const { Header, Sider, Content } = Layout;

const MainLayout: React.FC = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { user, logout } = useAuthStore();

  const menuItems = [
    {
      key: '/dashboard',
      icon: <DashboardOutlined />,
      label: <Link to="/dashboard">仪表盘</Link>,
    },
    {
      key: '/devices',
      icon: <AppstoreOutlined />,
      label: <Link to="/devices">设备管理</Link>,
    },
    {
      key: '/changes',
      icon: <DiffOutlined />,
      label: <Link to="/changes">变更监控</Link>,
    },
    {
      key: '/tickets',
      icon: <FileTextOutlined />,
      label: <Link to="/tickets">工单审批</Link>,
    },
    {
      key: '/reports',
      icon: <FileSearchOutlined />,
      label: <Link to="/reports">报表中心</Link>,
    },
    {
      key: '/config-history',
      icon: <HistoryOutlined />,
      label: <Link to="/config-history">配置历史</Link>,
    },
    {
      key: '/health-scores',
      icon: <HeartOutlined />,
      label: <Link to="/health-scores">健康评分</Link>,
    },
    {
      key: '/audit-logs',
      icon: <AuditOutlined />,
      label: <Link to="/audit-logs">审计日志</Link>,
    },
  ];

  const userMenu = {
    items: [
      {
        key: 'logout',
        icon: <LogoutOutlined />,
        label: '退出登录',
        onClick: () => {
          logout();
          navigate('/login');
        },
      },
    ],
  };

  const getSelectedKey = () => {
    if (location.pathname.startsWith('/devices')) return '/devices';
    if (location.pathname.startsWith('/changes')) return '/changes';
    if (location.pathname.startsWith('/tickets')) return '/tickets';
    if (location.pathname.startsWith('/reports')) return '/reports';
    if (location.pathname.startsWith('/config-history')) return '/config-history';
    if (location.pathname.startsWith('/health-scores')) return '/health-scores';
    if (location.pathname.startsWith('/audit-logs')) return '/audit-logs';
    return location.pathname;
  };

  return (
    <Layout className="app-layout">
      <Sider
        width={220}
        theme="dark"
        style={{
          overflow: 'auto',
          height: '100vh',
          position: 'sticky',
          top: 0,
          left: 0,
        }}
      >
        <div
          style={{
            height: 64,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            color: '#fff',
            fontSize: 16,
            fontWeight: 600,
            borderBottom: '1px solid rgba(255,255,255,0.1)',
          }}
        >
          🔐 NetCMDB
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[getSelectedKey()]}
          items={menuItems}
          style={{ borderRight: 0, marginTop: 8 }}
        />
      </Sider>
      <Layout>
        <Header className="app-header">
          <div style={{ fontSize: 16, fontWeight: 500 }}>网络设备配置管理系统</div>
          <Space size={16}>
            <Badge count={0} size="small">
              <BellOutlined style={{ fontSize: 18, cursor: 'pointer' }} />
            </Badge>
            <Dropdown menu={userMenu} placement="bottomRight">
              <Space style={{ cursor: 'pointer' }}>
                <Avatar size="small" icon={<UserOutlined />} />
                <span>{user?.full_name || user?.username}</span>
              </Space>
            </Dropdown>
          </Space>
        </Header>
        <Content className="app-content">
          <Outlet />
        </Content>
      </Layout>
    </Layout>
  );
};

export default MainLayout;
