import {
  AppstoreOutlined,
  DatabaseOutlined,
  FunnelPlotOutlined,
  NodeIndexOutlined,
  ShareAltOutlined,
} from "@ant-design/icons";
import { Button, Layout, Menu, Space, Tag, Typography, message } from "antd";
import { useMemo, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import { getPreferredApiBase, systemApi } from "../api/client";

const { Header, Content, Sider } = Layout;

const menus = [
  { key: "/", label: "工作流首页", icon: <NodeIndexOutlined /> },
  { key: "/collection", label: "采集节点", icon: <FunnelPlotOutlined /> },
  { key: "/storage", label: "入库节点", icon: <DatabaseOutlined /> },
  { key: "/analysis", label: "分析面板", icon: <AppstoreOutlined /> },
  { key: "/lineage", label: "血缘图谱", icon: <ShareAltOutlined /> },
];

export default function AppLayout({ children }) {
  const location = useLocation();
  const navigate = useNavigate();
  const [checking, setChecking] = useState(false);

  const selectedKeys = useMemo(() => {
    if (location.pathname === "/") return ["/"];
    const matched = menus.find((item) => item.key !== "/" && location.pathname.startsWith(item.key));
    return [matched?.key || "/"];
  }, [location.pathname]);

  const onCheckBackend = async () => {
    try {
      setChecking(true);
      const result = await systemApi.health();
      const apiBase = getPreferredApiBase();
      message.success(`后端已连接(status=${result.status})，当前API: ${apiBase}`);
    } catch (error) {
      message.error(`后端未连通: ${error.message}`);
    } finally {
      setChecking(false);
    }
  };

  return (
    <Layout className="page-shell">
      <Header className="brand-header" style={{ paddingInline: 24 }}>
        <div className="brand-header-inner">
          <Space direction="vertical" size={0} className="brand-left">
            <Typography.Text className="brand-title">DCAP Studio</Typography.Text>
            <Typography.Text className="brand-subtitle">工作流控制台</Typography.Text>
          </Space>
          <Typography.Text className="platform-slogan">配置驱动的数据采集与分析平台</Typography.Text>
          <Space className="brand-right">
            <Tag color="processing">API: {getPreferredApiBase() || "未设置"}</Tag>
            <Button size="small" loading={checking} onClick={onCheckBackend}>
              检查后端连接
            </Button>
          </Space>
        </div>
      </Header>
      <Layout>
        <Sider
          width={240}
          breakpoint="lg"
          collapsedWidth="0"
          style={{
            background: "#ffffffb8",
            borderRight: "1px solid #d7e5e3",
            backdropFilter: "blur(8px)",
          }}
        >
          <Menu
            mode="inline"
            selectedKeys={selectedKeys}
            items={menus}
            onClick={({ key }) => navigate(key)}
            style={{ borderInlineEnd: "none", paddingTop: 10, background: "transparent" }}
          />
        </Sider>
        <Layout>
          <Content className="layout-main">{children}</Content>
        </Layout>
      </Layout>
    </Layout>
  );
}
