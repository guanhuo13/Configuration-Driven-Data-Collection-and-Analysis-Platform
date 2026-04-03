import {
  Button,
  Card,
  Col,
  Descriptions,
  Dropdown,
  Empty,
  Form,
  Input,
  InputNumber,
  message,
  Popconfirm,
  Row,
  Select,
  Space,
  Switch,
  Table,
  Tag,
  Tabs,
  Tooltip,
  Tree,
  Typography,
} from "antd";
import { StarFilled } from "@ant-design/icons";
import { useEffect, useMemo, useState } from "react";

import { fileApi, storageApi, workflowApi } from "../api/client";

const dataTypes = ["integer", "string", "text", "float", "boolean", "datetime", "date", "json"];

function createField() {
  return {
    name: "",
    data_type: "string",
    nullable: true,
    primary_key: false,
    default: null,
  };
}

export default function StoragePage() {
  const [idBundle, setIdBundle] = useState({
    storage_id: "",
    ingestion_id: "",
  });
  const [configTree, setConfigTree] = useState([]);
  const [selectedConfigKey, setSelectedConfigKey] = useState("");

  const [model, setModel] = useState({
    model_id: "news_article_model",
    table_name: "news_article",
    version: "v1",
    fields: [
      { name: "id", data_type: "integer", nullable: false, primary_key: true, default: null },
      { name: "title", data_type: "string", nullable: false, primary_key: false, default: null },
      { name: "published_at", data_type: "datetime", nullable: true, primary_key: false, default: null },
    ],
  });
  const [mappings, setMappings] = useState([
    { csv_field: "id", model_field: "id", required: true, default_value: null },
    { csv_field: "title", model_field: "title", required: true, default_value: null },
  ]);

  const [databaseUrl, setDatabaseUrl] = useState("sqlite:///./runs/demo.db");
  const [sourceInputKey, setSourceInputKey] = useState("source_csv");
  const [csvPath, setCsvPath] = useState("runs/collection/news_article.csv");
  const [batchSize, setBatchSize] = useState(500);
  const [migrationEnabled, setMigrationEnabled] = useState(true);
  const [autoApply, setAutoApply] = useState(false);

  const [validateResponse, setValidateResponse] = useState(null);
  const [saveResponse, setSaveResponse] = useState(null);
  const [versions, setVersions] = useState([]);
  const [selectedVersion, setSelectedVersion] = useState("");
  const [oldModel, setOldModel] = useState(null);
  const [previewStatements, setPreviewStatements] = useState([]);
  const [precheckResponse, setPrecheckResponse] = useState(null);
  const [collectionConfigId, setCollectionConfigId] = useState("");
  const [collectionConfigMeta, setCollectionConfigMeta] = useState(null);
  const [csvPreview, setCsvPreview] = useState({ headers: [], rows: [] });
  const [csvPreviewLoading, setCsvPreviewLoading] = useState(false);
  const [dbDirectoryPath, setDbDirectoryPath] = useState("");
  const [dbCreateName, setDbCreateName] = useState("demo_storage");
  const [dbDocTree, setDbDocTree] = useState([]);
  const [dbOptions, setDbOptions] = useState([]);
  const [selectedDatabaseName, setSelectedDatabaseName] = useState("");
  const [dbModelPreview, setDbModelPreview] = useState(null);
  const [selectedDbDocKey, setSelectedDbDocKey] = useState("");
  const [selectedDbDocPath, setSelectedDbDocPath] = useState("");
  const [selectedDbDocFallbackPath, setSelectedDbDocFallbackPath] = useState("");
  const [runningStorageNode, setRunningStorageNode] = useState(false);
  const [storageRunSummary, setStorageRunSummary] = useState(null);

  useEffect(() => {
    refreshStorageIds();
    loadStorageConfigTree();
    loadDatabaseDocs();
    loadDatabaseDocTree();
  }, []);

  const refreshStorageIds = async () => {
    try {
      const data = await storageApi.newIds();
      setIdBundle(data);
    } catch (error) {
      message.warning(`生成入库ID失败: ${error.message}`);
    }
  };

  const loadStorageConfigTree = async () => {
    try {
      const data = await storageApi.getConfigTree();
      const nextTree = Array.isArray(data) ? data : [];
      setConfigTree(nextTree);
      setSelectedConfigKey((prev) => (prev && findNodeByKey(nextTree, prev) ? prev : ""));
    } catch (error) {
      message.warning(`读取入库配置树失败: ${error.message}`);
    }
  };

  const loadDatabaseDocTree = async () => {
    try {
      const data = await storageApi.getDatabaseDocTree();
      setDbDocTree(data || []);
    } catch (error) {
      message.warning(`读取数据库文档树失败: ${error.message}`);
    }
  };

  const loadDatabaseDocs = async () => {
    try {
      const data = await storageApi.listDatabaseDocs();
      setDbOptions(data || []);
    } catch (error) {
      message.warning(`读取数据库列表失败: ${error.message}`);
    }
  };

  const onSelectDbDirectory = async () => {
    try {
      const data = await storageApi.selectDatabaseDir();
      setDbDirectoryPath(data.directory_path || "");
      message.success(`已选择目录: ${data.directory_path}`);
    } catch (error) {
      message.error(`选择目录失败: ${error.message}`);
    }
  };

  const onCreateDatabase = async () => {
    if (!dbDirectoryPath.trim()) {
      message.warning("请先选择数据库创建位置");
      return;
    }
    if (!dbCreateName.trim()) {
      message.warning("请输入数据库名称");
      return;
    }
    try {
      const created = await storageApi.createDatabase(dbDirectoryPath.trim(), dbCreateName.trim());
      message.success(`数据库已创建: ${created.database_path}`);
      setSelectedDatabaseName(created.database_name);
      setDatabaseUrl(`sqlite:///${created.database_path.replace(/\\/g, "/")}`);
      await loadDatabaseDocs();
      await loadDatabaseDocTree();
    } catch (error) {
      message.error(`创建数据库失败: ${error.message}`);
    }
  };

  const onSelectDatabase = (databaseName) => {
    setSelectedDatabaseName(databaseName || "");
    const picked = (dbOptions || []).find((item) => item.database_name === databaseName);
    if (picked?.database_path) {
      setDatabaseUrl(`sqlite:///${picked.database_path.replace(/\\/g, "/")}`);
    }
  };

  function findNodeByKey(nodes, key) {
    for (const node of nodes || []) {
      if (node.key === key) return node;
      const fromChildren = findNodeByKey(node.children || [], key);
      if (fromChildren) return fromChildren;
    }
    return null;
  }

  function getParentFolder(key) {
    const idx = key.lastIndexOf("/");
    if (idx < 0) return "";
    return key.slice(0, idx);
  }

  function resolveTargetFolder() {
    if (!selectedConfigKey) return "";
    const node = findNodeByKey(configTree, selectedConfigKey);
    if (!node) return "";
    if (node.kind === "folder") return node.key;
    return getParentFolder(node.key);
  }

  function removeNodeByKey(nodes, targetKey) {
    return (nodes || []).reduce((acc, node) => {
      if (node.key === targetKey) {
        return acc;
      }
      const children = node.children || [];
      const nextChildren = children.length ? removeNodeByKey(children, targetKey) : children;
      if (nextChildren !== children) {
        acc.push({ ...node, children: nextChildren });
      } else {
        acc.push(node);
      }
      return acc;
    }, []);
  }

  const onCreateFolder = async () => {
    const folderName = window.prompt("请输入入库配置文件夹名称");
    if (!folderName || !folderName.trim()) {
      return;
    }
    try {
      await storageApi.createConfigFolder(resolveTargetFolder() || null, folderName.trim());
      message.success("文件夹已创建");
      await loadStorageConfigTree();
    } catch (error) {
      message.error(`创建文件夹失败: ${error.message}`);
    }
  };

  const onRenameFolder = async (folderPath, currentName) => {
    const newName = window.prompt("请输入新的文件夹名称", currentName || "");
    if (!newName || !newName.trim()) {
      return;
    }
    try {
      await storageApi.renameConfigFolder(folderPath, newName.trim());
      message.success("文件夹已重命名");
      await loadStorageConfigTree();
    } catch (error) {
      message.error(`重命名失败: ${error.message}`);
    }
  };

  const onDeleteFolder = (folderPath) => {
    const affected = selectedConfigKey && (selectedConfigKey === folderPath || selectedConfigKey.startsWith(`${folderPath}/`));
    if (affected) {
      setSelectedConfigKey("");
    }
    setConfigTree((prev) => removeNodeByKey(prev, folderPath));
    message.success(`文件夹已从前端视图删除: ${folderPath}`);
  };

  const onDeleteConfig = async (node) => {
    try {
      const data = await fileApi.deleteFile(node.path);
      if (selectedConfigKey === node.key) {
        setSelectedConfigKey("");
      }
      setConfigTree((prev) => removeNodeByKey(prev, node.key));
      message.success(`配置已删除: ${data?.data?.path || node.path}`);
    } catch (error) {
      message.error(`删除配置失败: ${error.message}`);
    }
  };

  const onOpenSelectedStorageConfigDirectory = async () => {
    if (!selectedConfigKey) {
      message.warning("请先在入库配置树中选择一个节点");
      return;
    }
    const node = findNodeByKey(configTree, selectedConfigKey);
    if (!node?.path) {
      message.warning("当前选中节点缺少可打开路径");
      return;
    }
    try {
      await fileApi.openDirectory(node.path);
      message.success("已打开选中项所在目录");
    } catch (error) {
      message.error(`打开目录失败: ${error.message}`);
    }
  };

  const renderTreeTitle = (node) => {
    const items =
      node.kind === "folder"
        ? [
            { key: "rename", label: "重命名" },
            { key: "delete", label: "删除", danger: true },
          ]
        : [
            {
              key: "delete",
              danger: true,
              label: (
                <Popconfirm
                  title="确认删除该配置吗？"
                  description="删除后不可恢复。"
                  okText="删除"
                  cancelText="取消"
                  onConfirm={() => onDeleteConfig(node)}
                >
                  <span style={{ color: "#ff4d4f" }} onClick={(event) => event.stopPropagation()}>
                    删除配置
                  </span>
                </Popconfirm>
              ),
            },
          ];

    return (
      <Dropdown
        trigger={["contextMenu"]}
        menu={{
          items,
          onClick: ({ key }) => {
            if (node.kind === "folder" && key === "rename") {
              onRenameFolder(node.key, node.title);
            } else if (node.kind === "folder" && key === "delete") {
              onDeleteFolder(node.key);
            }
          },
        }}
      >
        <div style={{ display: "block", width: "100%" }}>{node.title}</div>
      </Dropdown>
    );
  };

  const onDeleteDatabaseDocNode = async (node) => {
    try {
      const data = await storageApi.deleteDatabaseDocNode(
        node.kind,
        node.database_name,
        node.kind === "model" ? node.model_id : null
      );

      const verifyText = data.exists_after === false ? "（主机文件系统已删除）" : "（请检查权限或路径）";
      if (data.deleted_database_file) {
        const dbVerify = data.database_file_exists_after === false ? "（数据库文件已删除）" : "（数据库文件删除异常）";
        message.success(`已删除: ${data.deleted_path} ${verifyText}，并删除数据库文件: ${data.deleted_database_file} ${dbVerify}`);
      } else {
        message.success(`已删除: ${data.deleted_path} ${verifyText}`);
      }

      const selectedOnDeletedNode =
        selectedDbDocKey === node.key ||
        (node.kind === "database" && selectedDbDocKey && selectedDbDocKey.startsWith(`${node.key}/`));
      if (selectedOnDeletedNode) {
        setSelectedDbDocKey("");
        setSelectedDbDocPath("");
        setSelectedDbDocFallbackPath("");
        setDbModelPreview(null);
      }

      if (node.kind === "database" && selectedDatabaseName === node.database_name) {
        setSelectedDatabaseName("");
      }

      setDbDocTree((prev) => removeNodeByKey(prev, node.key));
      await loadDatabaseDocs();
    } catch (error) {
      message.error(`删除失败: ${error.message}`);
    }
  };

  const renderDbDocTreeTitle = (node) => {
    const items = [{ key: "delete", label: "删除", danger: true }];
    return (
      <Dropdown
        trigger={["contextMenu"]}
        menu={{
          items,
          onClick: ({ key }) => {
            if (key === "delete") {
              onDeleteDatabaseDocNode(node);
            }
          },
        }}
      >
        <div style={{ display: "block", width: "100%" }}>{node.title}</div>
      </Dropdown>
    );
  };

  const onSelectDatabaseDocTree = async (keys, info) => {
    const key = (keys && keys[0]) || "";
    setSelectedDbDocKey(key);
    const node = info?.node;
    if (!node) return;
    setSelectedDbDocPath(node.path || node.database_path || "");
    setSelectedDbDocFallbackPath(node.doc_path || "");
    if (node.kind === "database") {
      onSelectDatabase(node.database_name);
      return;
    }

    if (node.kind === "model") {
      try {
        const data = await storageApi.loadDatabaseDocModel(node.database_name, node.model_id);
        setDbModelPreview(data);
        if (data.config?.model) {
          setModel((prev) => ({ ...prev, ...data.config.model }));
        }
        if (Array.isArray(data.config?.mappings)) {
          setMappings(data.config.mappings);
        }
        message.success(`已加载模型文档: ${node.model_id}`);
      } catch (error) {
        message.error(`加载模型文档失败: ${error.message}`);
      }
    }
  };

  const onOpenSelectedDbDocDirectory = async () => {
    if (!selectedDbDocPath) {
      message.warning("请先在数据库文档树中选择一个节点");
      return;
    }
    try {
      await fileApi.openDirectory(selectedDbDocPath);
      message.success("已打开选中项所在目录");
    } catch (error) {
      if (selectedDbDocFallbackPath && selectedDbDocFallbackPath !== selectedDbDocPath) {
        try {
          await fileApi.openDirectory(selectedDbDocFallbackPath);
          message.success("已打开选中项文档目录");
          return;
        } catch {
          // Keep original error below for clearer user feedback.
        }
      }
      message.error(`打开目录失败: ${error.message}`);
    }
  };

  const onValidate = async () => {
    try {
      const data = await storageApi.validateModel(model);
      setValidateResponse(data);
      message.success(data.valid ? "模型校验通过" : "模型校验失败，请查看错误");
    } catch (error) {
      message.error(`模型校验失败: ${error.message}`);
    }
  };

  const onSave = async () => {
    try {
      const data = await storageApi.saveModel(model);
      setSaveResponse(data);
      if (selectedDatabaseName) {
        const docPayload = {
          model,
          mappings,
          storage: {
            database_url: databaseUrl,
            source_input_key: sourceInputKey,
            batch_size: batchSize,
            migration: {
              enabled: migrationEnabled,
              auto_apply: autoApply,
              previous_model: oldModel,
            },
          },
          collection_config_id: collectionConfigId,
          csv_path: csvPath,
          saved_at: new Date().toISOString(),
        };
        await storageApi.saveDatabaseDocModel(selectedDatabaseName, model.model_id, docPayload);
        await loadDatabaseDocTree();
      }
      message.success(`模型已保存: ${data.path}`);
    } catch (error) {
      message.error(`模型保存失败: ${error.message}`);
    }
  };

  const onLoadVersions = async () => {
    try {
      const data = await storageApi.listVersions(model.model_id);
      setVersions(data || []);
      message.success("版本读取完成");
    } catch (error) {
      message.error(`读取版本失败: ${error.message}`);
    }
  };

  const onLoadVersionModel = async () => {
    if (!selectedVersion) {
      message.warning("请先选择版本");
      return;
    }
    try {
      const data = await storageApi.getVersion(model.model_id, selectedVersion);
      setOldModel(data);
      message.success("旧版本模型已加载");
    } catch (error) {
      message.error(`加载版本失败: ${error.message}`);
    }
  };

  const onPreviewMigration = async () => {
    if (!oldModel) {
      message.warning("请先加载旧版本模型");
      return;
    }
    try {
      const data = await storageApi.previewMigration(oldModel, model);
      setPreviewStatements(data.statements || []);
      message.success("迁移预览已生成");
    } catch (error) {
      message.error(`迁移预览失败: ${error.message}`);
    }
  };

  const onApplyMigration = async () => {
    if (!previewStatements.length) {
      message.warning("当前没有可执行的 SQL 语句");
      return;
    }
    try {
      const data = await storageApi.applyMigration(databaseUrl, previewStatements);
      message.success(`迁移执行完成，语句数: ${data.statement_count}`);
    } catch (error) {
      message.error(`迁移执行失败: ${error.message}`);
    }
  };

  const onPrecheck = async () => {
    try {
      const payload = {
        database_url: databaseUrl,
        source_input_key: sourceInputKey,
        batch_size: batchSize,
        model,
        mapping: mappings,
        migration: {
          enabled: migrationEnabled,
          auto_apply: autoApply,
          previous_model: oldModel,
        },
      };
      const data = await storageApi.precheck(csvPath, payload);
      setPrecheckResponse(data);
      message.success(data.ok ? "预检通过" : "预检未通过");
    } catch (error) {
      message.error(`预检失败: ${error.message}`);
    }
  };

  const onResolveCollectionCsv = async () => {
    if (!collectionConfigId.trim()) {
      message.warning("请先输入采集配置ID");
      return;
    }
    try {
      const data = await storageApi.resolveCollectionCsv(collectionConfigId.trim());
      setCollectionConfigMeta(data);
      setCsvPath(data.csv_path);
      if (data.exists) {
        message.success(`已定位 CSV: ${data.csv_path}`);
        await onPreviewCsv(data.csv_path);
      } else {
        message.warning(`已解析到 CSV 路径但文件不存在: ${data.csv_path}`);
      }
    } catch (error) {
      message.error(`读取采集配置失败: ${error.message}`);
    }
  };

  const onPreviewCsv = async (pathArg) => {
    const targetPath = (pathArg || csvPath || "").trim();
    if (!targetPath) {
      message.warning("请先填写 csv_path");
      return;
    }

    try {
      setCsvPreviewLoading(true);
      const data = await storageApi.previewCsv(targetPath, 20);
      setCsvPreview({ headers: data.headers || [], rows: data.rows || [] });
      message.success(`CSV 预览完成，共加载 ${data.rows?.length || 0} 行样本`);
    } catch (error) {
      message.error(`CSV 预览失败: ${error.message}`);
    } finally {
      setCsvPreviewLoading(false);
    }
  };

  const waitRunCompleted = async (runId) => {
    const terminalStates = ["success", "failed", "cancelled"];
    for (let i = 0; i < 60; i += 1) {
      const run = await workflowApi.getRun(runId);
      if (terminalStates.includes(run.status)) {
        return run;
      }
      await new Promise((resolve) => {
        setTimeout(resolve, 1000);
      });
    }
    return await workflowApi.getRun(runId);
  };

  const onRunStorageNode = async () => {
    const selectedDatabase = (dbOptions || []).find((item) => item.database_name === selectedDatabaseName);
    const selectedDatabasePath = String(selectedDatabase?.database_path || "").trim();
    if (!selectedDatabaseName || !selectedDatabasePath) {
      message.warning("请先在模型层设计器中选择目标数据库");
      return;
    }
    const effectiveDatabaseUrl = `sqlite:///${selectedDatabasePath.replace(/\\/g, "/")}`;

    if (!csvPath.trim()) {
      message.warning("请先填写 csv_path");
      return;
    }
    if (!model.model_id.trim() || !model.table_name.trim() || !model.version.trim()) {
      message.warning("请先完善 model_id / table_name / version");
      return;
    }

    const nodeId = `sto_run_${Date.now()}`;
    const workflow = {
      workflow_id: `wf_storage_${Date.now()}`,
      name: `入库节点执行_${idBundle.ingestion_id || "adhoc"}`,
      execution: {
        max_concurrency: 1,
        failure_policy: "fail_fast",
      },
      nodes: [
        {
          node_id: nodeId,
          node_type: "storage",
          name: "入库节点运行",
          depends_on: [],
          input_bindings: [
            {
              input_key: sourceInputKey,
              artifact_type: "csv",
              literal_value: {
                csv_path: csvPath,
              },
            },
          ],
          output_bindings: [{ output_key: "table_output", artifact_type: "table" }],
          parameters: {
            storage: {
              database_url: effectiveDatabaseUrl,
              source_input_key: sourceInputKey,
              model,
              mapping: mappings.map((item) => ({
                ...item,
                required: Boolean(item.required),
              })),
              migration: {
                enabled: migrationEnabled,
                auto_apply: autoApply,
                previous_model: oldModel,
              },
              batch_size: batchSize,
            },
          },
        },
      ],
    };

    try {
      setRunningStorageNode(true);
      setDatabaseUrl(effectiveDatabaseUrl);
      const submit = await workflowApi.execute(workflow);
      if (!submit.accepted || !submit.run_id) {
        message.error(submit.message || "运行请求未被接收");
        return;
      }
      message.success(`入库运行已提交: ${submit.run_id}`);
      const runDetail = await waitRunCompleted(submit.run_id);
      setStorageRunSummary(runDetail);
      if (runDetail.status === "success") {
        message.success("入库节点执行成功");
      } else {
        message.warning(`入库节点执行结束，状态: ${runDetail.status}`);
      }
    } catch (error) {
      message.error(`入库节点执行失败: ${error.message}`);
    } finally {
      setRunningStorageNode(false);
    }
  };

  const mappingPreview = useMemo(
    () =>
      mappings.map((item) => ({
        ...item,
        required: Boolean(item.required),
      })),
    [mappings]
  );

  const storageConfigPreview = useMemo(() => {
    return {
      ids: idBundle,
      storage: {
        database_url: databaseUrl,
        selected_database_name: selectedDatabaseName,
        source_input_key: sourceInputKey,
        collection_config_id: collectionConfigId,
        model,
        mapping: mappingPreview,
        migration: {
          enabled: migrationEnabled,
          auto_apply: autoApply,
          previous_model: oldModel,
        },
        batch_size: batchSize,
      },
    };
  }, [
    autoApply,
    batchSize,
    collectionConfigId,
    databaseUrl,
    idBundle,
    mappingPreview,
    migrationEnabled,
    model,
    oldModel,
    selectedDatabaseName,
    sourceInputKey,
  ]);

  const csvPreviewColumns = useMemo(() => {
    return (csvPreview.headers || []).map((key) => ({
      title: key,
      dataIndex: key,
      key,
      ellipsis: true,
    }));
  }, [csvPreview.headers]);

  const onSaveStorageConfig = async () => {
    if (!idBundle.ingestion_id) {
      message.warning("ingestion_id 为空，请先刷新ID");
      return;
    }
    try {
      const folderPath = resolveTargetFolder() || null;
      const payload = {
        ...storageConfigPreview,
        model,
        mappings,
        csv_path: csvPath,
        saved_at: new Date().toISOString(),
      };
      const data = await storageApi.saveConfig(folderPath, idBundle.ingestion_id, payload);
      message.success(`配置已保存: ${data.config_path}`);
      await loadStorageConfigTree();
    } catch (error) {
      message.error(`保存入库配置失败: ${error.message}`);
    }
  };

  const applyLoadedStorageConfig = (config) => {
    if (!config || typeof config !== "object") {
      message.error("配置内容格式错误");
      return;
    }
    if (config.ids) {
      setIdBundle((prev) => ({ ...prev, ...config.ids }));
    }
    if (config.storage?.database_url) {
      setDatabaseUrl(config.storage.database_url);
    }
    if (config.storage?.source_input_key) {
      setSourceInputKey(config.storage.source_input_key);
    }
    if (typeof config.storage?.selected_database_name === "string") {
      setSelectedDatabaseName(config.storage.selected_database_name);
    }
    if (typeof config.collection_config_id === "string") {
      setCollectionConfigId(config.collection_config_id);
    } else if (typeof config.storage?.collection_config_id === "string") {
      setCollectionConfigId(config.storage.collection_config_id);
    }
    if (typeof config.storage?.batch_size === "number") {
      setBatchSize(config.storage.batch_size);
    }
    if (typeof config.csv_path === "string") {
      setCsvPath(config.csv_path);
    }
    if (config.storage?.migration) {
      setMigrationEnabled(Boolean(config.storage.migration.enabled));
      setAutoApply(Boolean(config.storage.migration.auto_apply));
      setOldModel(config.storage.migration.previous_model || null);
    }
    if (config.model) {
      setModel((prev) => ({ ...prev, ...config.model }));
    }
    if (Array.isArray(config.mappings)) {
      setMappings(config.mappings);
    } else if (Array.isArray(config.storage?.mapping)) {
      setMappings(config.storage.mapping);
    }
  };

  const onSelectTree = async (keys, info) => {
    const key = (keys && keys[0]) || "";
    setSelectedConfigKey(key);
    if (!key || info?.node?.kind !== "config") {
      return;
    }
    try {
      const data = await storageApi.loadConfig(key);
      applyLoadedStorageConfig(data.config);
      message.success(`已加载入库配置: ${key}`);
    } catch (error) {
      message.error(`加载配置失败: ${error.message}`);
    }
  };

  return (
    <Space direction="vertical" size={16} style={{ width: "100%" }} className="fade-stagger">
      <div className="hero-panel">
        <Typography.Title level={3} style={{ color: "#ebfffd", marginTop: 0 }}>
          入库模块可视化建模工具
        </Typography.Title>
        <Typography.Paragraph style={{ color: "#cdeae6", marginBottom: 0 }}>
          用 UI 管理字段版本、迁移预览和 CSV 到模型映射，减少手写 SQL 的出错率。
        </Typography.Paragraph>
      </div>

      <Row gutter={[16, 16]}>
        <Col xs={24} lg={8}>
          <Card
            className="surface-card"
            title={
              <Space size={6} align="center">
                <Tooltip
                  color="#000"
                  title={<span style={{ color: "#fff" }}>文件夹只能进入配置目录手动删除</span>}
                >
                  <StarFilled style={{ fontSize: 14, lineHeight: 1, color: "#111", cursor: "help" }} />
                </Tooltip>
                <span>入库配置树</span>
              </Space>
            }
            extra={
              <Space>
                <Button size="small" onClick={onCreateFolder}>
                  新建文件夹
                </Button>
                <Button size="small" onClick={onOpenSelectedStorageConfigDirectory}>
                  打开选中文件目录
                </Button>
                <Button size="small" type="primary" onClick={onSaveStorageConfig}>
                  保存当前配置
                </Button>
              </Space>
            }
          >
            {configTree.length ? (
              <Tree
                blockNode
                treeData={configTree}
                selectedKeys={selectedConfigKey ? [selectedConfigKey] : []}
                onSelect={onSelectTree}
                titleRender={renderTreeTitle}
              />
            ) : (
              <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无配置，可先保存一次" />
            )}
          </Card>
        </Col>
        <Col xs={24} lg={16}>
          <Card className="surface-card" title="入库ID显示">
            <Descriptions size="small" bordered column={2}>
              <Descriptions.Item label="存储ID(storage_id)">{idBundle.storage_id || "-"}</Descriptions.Item>
              <Descriptions.Item label="入库ID(ingestion_id)">{idBundle.ingestion_id || "-"}</Descriptions.Item>
            </Descriptions>
            <Space style={{ marginTop: 12 }}>
              <Button onClick={refreshStorageIds}>刷新一组ID</Button>
              <Button type="primary" loading={runningStorageNode} onClick={onRunStorageNode}>
                运行入库节点
              </Button>
              <Button onClick={loadStorageConfigTree}>刷新配置树</Button>
            </Space>

            {storageRunSummary ? (
              <Descriptions size="small" bordered column={1} style={{ marginTop: 12 }}>
                <Descriptions.Item label="最近运行ID(run_id)">{storageRunSummary.run_id}</Descriptions.Item>
                <Descriptions.Item label="workflow_id">{storageRunSummary.workflow_id}</Descriptions.Item>
                <Descriptions.Item label="状态(status)">{storageRunSummary.status}</Descriptions.Item>
              </Descriptions>
            ) : null}
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]}>
        <Col xs={24}>
          <Card
            className="surface-card"
            title={
              <Space size={6} align="center">
                <span>数据库文档树</span>
                <Tooltip
                  color="#000"
                  title={<span style={{ color: "#fff" }}>数据库文件只能进入配置目录手动删除，全部删除后会回退到默认文件夹</span>}
                >
                  <span style={{ fontSize: 14, lineHeight: 1, cursor: "help" }}>★</span>
                </Tooltip>
              </Space>
            }
            extra={
              <Button size="small" onClick={onOpenSelectedDbDocDirectory}>
                打开选中文件目录
              </Button>
            }
          >
            {dbDocTree.length ? (
              <Tree
                blockNode
                treeData={dbDocTree}
                selectedKeys={selectedDbDocKey ? [selectedDbDocKey] : []}
                titleRender={renderDbDocTreeTitle}
                onSelect={onSelectDatabaseDocTree}
              />
            ) : (
              <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无数据库文档，先创建一个数据库" />
            )}

            {dbModelPreview ? (
              <>
                <Typography.Title level={5} style={{ marginTop: 12 }}>
                  模型文档预览
                </Typography.Title>
                <Input.TextArea
                  className="code-box"
                  autoSize={{ minRows: 8, maxRows: 16 }}
                  readOnly
                  value={JSON.stringify(dbModelPreview.config || {}, null, 2)}
                />
              </>
            ) : null}
          </Card>
        </Col>
      </Row>

      <Card className="surface-card" title="入库编辑工作台">
        <Tabs
          destroyOnHidden={false}
          items={[
            {
              key: "tab-db-create",
              label: "数据库创建位置",
              children: (
                <Form layout="vertical">
                  <Form.Item label="创建目录">
                    <Input
                      value={dbDirectoryPath}
                      onChange={(event) => setDbDirectoryPath(event.target.value)}
                      placeholder="点击下侧按钮从系统资源管理器选择创建目录"
                    />
                  </Form.Item>
                  <Form.Item label="数据库名称">
                    <Input value={dbCreateName} onChange={(event) => setDbCreateName(event.target.value)} placeholder="如 news_storage" />
                  </Form.Item>
                  <Space wrap>
                    <Button onClick={onSelectDbDirectory}>选择创建位置</Button>
                    <Button type="primary" onClick={onCreateDatabase}>
                      创建数据库文件
                    </Button>
                    <Button onClick={loadDatabaseDocs}>刷新数据库列表</Button>
                  </Space>
                </Form>
              ),
            },
            {
              key: "tab-model-mapping",
              label: "模型设计与映射",
              children: (
                <Space direction="vertical" size={16} style={{ width: "100%" }}>
                  <Row gutter={[16, 16]}>
                    <Col xs={24} lg={15}>
                      <Card className="surface-card" title="模型层设计器">
                        <Space style={{ marginBottom: 10 }}>
                          <Tag color="processing">storage_id: {idBundle.storage_id || "-"}</Tag>
                          <Tag color="gold">ingestion_id: {idBundle.ingestion_id || "-"}</Tag>
                        </Space>
                        <Form layout="vertical">
                          <Form.Item label="选择数据库（来自数据库文档）">
                            <Select
                              allowClear
                              value={selectedDatabaseName || undefined}
                              placeholder="请选择数据库文档中的数据库"
                              options={(dbOptions || []).map((item) => ({ value: item.database_name, label: `${item.database_name} (${item.database_path})` }))}
                              onChange={onSelectDatabase}
                            />
                          </Form.Item>
                        </Form>
                        <Row gutter={10}>
                          <Col span={8}>
                            <Form layout="vertical">
                              <Form.Item label="model_id">
                                <Input value={model.model_id} onChange={(event) => setModel((prev) => ({ ...prev, model_id: event.target.value }))} />
                              </Form.Item>
                            </Form>
                          </Col>
                          <Col span={8}>
                            <Form layout="vertical">
                              <Form.Item label="table_name">
                                <Input value={model.table_name} onChange={(event) => setModel((prev) => ({ ...prev, table_name: event.target.value }))} />
                              </Form.Item>
                            </Form>
                          </Col>
                          <Col span={8}>
                            <Form layout="vertical">
                              <Form.Item label="version">
                                <Input value={model.version} onChange={(event) => setModel((prev) => ({ ...prev, version: event.target.value }))} />
                              </Form.Item>
                            </Form>
                          </Col>
                        </Row>

                        <Table
                          rowKey={(_, index) => `${index}`}
                          size="small"
                          pagination={false}
                          dataSource={model.fields}
                          columns={[
                            {
                              title: "字段名",
                              dataIndex: "name",
                              key: "name",
                              render: (_, record, index) => (
                                <Input
                                  value={record.name}
                                  onChange={(event) => {
                                    const next = [...model.fields];
                                    next[index].name = event.target.value;
                                    setModel((prev) => ({ ...prev, fields: next }));
                                  }}
                                />
                              ),
                            },
                            {
                              title: "类型",
                              dataIndex: "data_type",
                              key: "data_type",
                              render: (_, record, index) => (
                                <Select
                                  value={record.data_type}
                                  options={dataTypes.map((type) => ({ value: type, label: type }))}
                                  onChange={(value) => {
                                    const next = [...model.fields];
                                    next[index].data_type = value;
                                    setModel((prev) => ({ ...prev, fields: next }));
                                  }}
                                />
                              ),
                            },
                            {
                              title: "可空",
                              dataIndex: "nullable",
                              key: "nullable",
                              render: (_, record, index) => (
                                <Switch
                                  size="small"
                                  checked={record.nullable}
                                  onChange={(checked) => {
                                    const next = [...model.fields];
                                    next[index].nullable = checked;
                                    setModel((prev) => ({ ...prev, fields: next }));
                                  }}
                                />
                              ),
                            },
                            {
                              title: "主键",
                              dataIndex: "primary_key",
                              key: "primary_key",
                              render: (_, record, index) => (
                                <Switch
                                  size="small"
                                  checked={record.primary_key}
                                  onChange={(checked) => {
                                    const next = model.fields.map((item, itemIndex) => ({
                                      ...item,
                                      primary_key: itemIndex === index ? checked : false,
                                    }));
                                    setModel((prev) => ({ ...prev, fields: next }));
                                  }}
                                />
                              ),
                            },
                            {
                              title: "删除",
                              key: "remove",
                              render: (_, __, index) => (
                                <Button
                                  danger
                                  size="small"
                                  onClick={() => setModel((prev) => ({ ...prev, fields: prev.fields.filter((_, idx) => idx !== index) }))}
                                >
                                  删除
                                </Button>
                              ),
                            },
                          ]}
                        />

                        <Space style={{ marginTop: 12 }}>
                          <Button type="dashed" onClick={() => setModel((prev) => ({ ...prev, fields: [...prev.fields, createField()] }))}>
                            新增字段
                          </Button>
                          <Button onClick={onValidate}>模型校验</Button>
                          <Button type="primary" onClick={onSave}>
                            保存模型
                          </Button>
                        </Space>
                      </Card>
                    </Col>

                    <Col xs={24} lg={9}>
                      <Card className="surface-card" title="模型验证与保存反馈">
                        {validateResponse ? (
                          <Descriptions column={1} size="small" bordered>
                            <Descriptions.Item label="valid">{String(validateResponse.valid)}</Descriptions.Item>
                            <Descriptions.Item label="errors">{(validateResponse.errors || []).join("; ") || "无"}</Descriptions.Item>
                          </Descriptions>
                        ) : (
                          <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="尚未校验" />
                        )}
                        <div style={{ height: 12 }} />
                        {saveResponse ? (
                          <Descriptions column={1} size="small" bordered>
                            <Descriptions.Item label="model_id">{saveResponse.model_id}</Descriptions.Item>
                            <Descriptions.Item label="version">{saveResponse.version}</Descriptions.Item>
                            <Descriptions.Item label="path">{saveResponse.path}</Descriptions.Item>
                          </Descriptions>
                        ) : (
                          <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="尚未保存" />
                        )}
                      </Card>
                    </Col>
                  </Row>

                  <Row gutter={[16, 16]}>
                    <Col xs={24} lg={14}>
                      <Card className="surface-card" title="模型映射界面（CSV -> 模型）">
                        <Table
                          rowKey={(_, index) => `${index}`}
                          size="small"
                          pagination={false}
                          dataSource={mappings}
                          columns={[
                            {
                              title: "csv_field",
                              dataIndex: "csv_field",
                              key: "csv_field",
                              render: (_, record, index) => (
                                <Input
                                  value={record.csv_field}
                                  onChange={(event) => {
                                    const next = [...mappings];
                                    next[index].csv_field = event.target.value;
                                    setMappings(next);
                                  }}
                                />
                              ),
                            },
                            {
                              title: "model_field",
                              dataIndex: "model_field",
                              key: "model_field",
                              render: (_, record, index) => (
                                <Select
                                  value={record.model_field}
                                  style={{ width: "100%" }}
                                  options={model.fields.map((field) => ({ value: field.name, label: field.name }))}
                                  onChange={(value) => {
                                    const next = [...mappings];
                                    next[index].model_field = value;
                                    setMappings(next);
                                  }}
                                />
                              ),
                            },
                            {
                              title: "required",
                              dataIndex: "required",
                              key: "required",
                              render: (_, record, index) => (
                                <Switch
                                  size="small"
                                  checked={record.required}
                                  onChange={(checked) => {
                                    const next = [...mappings];
                                    next[index].required = checked;
                                    setMappings(next);
                                  }}
                                />
                              ),
                            },
                            {
                              title: "删除",
                              key: "remove",
                              render: (_, __, index) => (
                                <Button danger size="small" onClick={() => setMappings((prev) => prev.filter((_, idx) => idx !== index))}>
                                  删
                                </Button>
                              ),
                            },
                          ]}
                        />

                        <Button style={{ marginTop: 12 }} type="dashed" onClick={() => setMappings((prev) => [...prev, { csv_field: "", model_field: "", required: false, default_value: null }])}>
                          新增映射
                        </Button>
                      </Card>
                    </Col>

                    <Col xs={24} lg={10}>
                      <Card className="surface-card" title="入库的采集配置 + CSV 预览">
                        <Form layout="vertical">
                          <Form.Item label="采集配置ID(collection_id)">
                            <Input
                              value={collectionConfigId}
                              onChange={(event) => setCollectionConfigId(event.target.value)}
                              placeholder="输入采集配置ID，如 col_20260329120000_ab12cd"
                            />
                          </Form.Item>
                          <Space wrap>
                            <Button type="primary" onClick={onResolveCollectionCsv}>
                              调用采集配置CSV
                            </Button>
                            <Button onClick={() => onPreviewCsv()}>刷新CSV预览</Button>
                          </Space>

                          {collectionConfigMeta ? (
                            <Descriptions size="small" bordered column={1} style={{ marginTop: 12 }}>
                              <Descriptions.Item label="配置路径">{collectionConfigMeta.config_path}</Descriptions.Item>
                              <Descriptions.Item label="CSV路径">{collectionConfigMeta.csv_path}</Descriptions.Item>
                              <Descriptions.Item label="文件存在">{String(collectionConfigMeta.exists)}</Descriptions.Item>
                            </Descriptions>
                          ) : null}

                          <Form.Item label="csv_path" style={{ marginTop: 12 }}>
                            <Input value={csvPath} onChange={(event) => setCsvPath(event.target.value)} />
                          </Form.Item>
                        </Form>

                        {csvPreview.rows.length ? (
                          <Table
                            rowKey={(_, index) => `${index}`}
                            loading={csvPreviewLoading}
                            style={{ marginTop: 8 }}
                            columns={csvPreviewColumns}
                            dataSource={csvPreview.rows}
                            size="small"
                            scroll={{ x: 640 }}
                            pagination={{ pageSize: 5 }}
                          />
                        ) : (
                          <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无 CSV 预览数据" />
                        )}
                      </Card>
                    </Col>
                  </Row>
                </Space>
              ),
            },
            {
              key: "tab-migration",
              label: "版本迁移与预检",
              children: (
                <Space direction="vertical" size={16} style={{ width: "100%" }}>
                  <Card className="surface-card" title="版本与迁移预览">
                    <Space wrap>
                      <Button onClick={onLoadVersions}>读取版本列表</Button>
                      <Select
                        value={selectedVersion || undefined}
                        placeholder="选择旧版本"
                        style={{ width: 150 }}
                        options={versions.map((item) => ({ value: item, label: item }))}
                        onChange={setSelectedVersion}
                      />
                      <Button onClick={onLoadVersionModel}>加载旧版本</Button>
                      <Button type="primary" onClick={onPreviewMigration}>
                        生成迁移预览
                      </Button>
                    </Space>

                    <div style={{ marginTop: 12 }}>
                      <Form layout="vertical">
                        <Form.Item label="database_url">
                          <Input value={databaseUrl} onChange={(event) => setDatabaseUrl(event.target.value)} />
                        </Form.Item>
                      </Form>
                    </div>
                    <Button danger onClick={onApplyMigration}>
                      执行迁移语句
                    </Button>

                    <Typography.Title level={5} style={{ marginTop: 16 }}>
                      SQL 预览
                    </Typography.Title>
                    {previewStatements.length === 0 ? (
                      <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无迁移语句" />
                    ) : (
                      <Input.TextArea className="code-box" readOnly autoSize={{ minRows: 6 }} value={previewStatements.join(";\n") + ";"} />
                    )}
                  </Card>

                  <Card className="surface-card" title="入库预检">
                    <Row gutter={10}>
                      <Col xs={24} md={8}>
                        <Form layout="vertical">
                          <Form.Item label="csv_path">
                            <Input value={csvPath} onChange={(event) => setCsvPath(event.target.value)} />
                          </Form.Item>
                        </Form>
                      </Col>
                      <Col xs={24} md={8}>
                        <Form layout="vertical">
                          <Form.Item label="source_input_key">
                            <Input value={sourceInputKey} onChange={(event) => setSourceInputKey(event.target.value)} />
                          </Form.Item>
                        </Form>
                      </Col>
                      <Col xs={24} md={8}>
                        <Form layout="vertical">
                          <Form.Item label="batch_size">
                            <InputNumber min={1} max={10000} value={batchSize} onChange={(value) => setBatchSize(value || 500)} style={{ width: "100%" }} />
                          </Form.Item>
                        </Form>
                      </Col>
                    </Row>

                    <Space>
                      <Typography.Text>migration.enabled</Typography.Text>
                      <Switch checked={migrationEnabled} onChange={setMigrationEnabled} />
                      <Typography.Text>auto_apply</Typography.Text>
                      <Switch checked={autoApply} onChange={setAutoApply} />
                      <Button type="primary" onClick={onPrecheck}>
                        执行预检
                      </Button>
                    </Space>

                    <div style={{ marginTop: 12 }}>
                      {precheckResponse ? (
                        <Descriptions column={1} size="small" bordered>
                          <Descriptions.Item label="ok">{String(precheckResponse.ok)}</Descriptions.Item>
                          <Descriptions.Item label="headers">{(precheckResponse.headers || []).join(", ") || "无"}</Descriptions.Item>
                          <Descriptions.Item label="errors">{(precheckResponse.errors || []).join("; ") || "无"}</Descriptions.Item>
                          <Descriptions.Item label="warnings">{(precheckResponse.warnings || []).join("; ") || "无"}</Descriptions.Item>
                        </Descriptions>
                      ) : (
                        <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="尚未预检" />
                      )}
                    </div>
                  </Card>
                </Space>
              ),
            },
          ]}
        />
      </Card>

      <Card className="surface-card" title="storage 节点参数预览">
        <Input.TextArea className="code-box" autoSize={{ minRows: 12, maxRows: 20 }} readOnly value={JSON.stringify(storageConfigPreview, null, 2)} />
      </Card>
    </Space>
  );
}
