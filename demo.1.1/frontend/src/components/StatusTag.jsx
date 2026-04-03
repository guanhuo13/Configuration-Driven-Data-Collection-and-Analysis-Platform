import { Tag } from "antd";

const palette = {
  waiting: "default",
  ready: "processing",
  running: "processing",
  retrying: "warning",
  success: "success",
  failed: "error",
  cancelled: "default",
  pending: "default",
};

export default function StatusTag({ value }) {
  return <Tag color={palette[value] || "default"}>{value || "unknown"}</Tag>;
}
