import networkx as nx

from dcap.models.task import WorkflowConfig, WorkflowValidationResult


class DAGValidator:
    def __init__(self, workflow: WorkflowConfig) -> None:
        self.workflow = workflow

    def validate(self) -> WorkflowValidationResult:
        graph = self._build_graph()
        errors: list[str] = []
        warnings: list[str] = []

        if not nx.is_directed_acyclic_graph(graph):
            errors.append("workflow dependency graph contains cycle")

        errors.extend(self._validate_input_bindings())

        topo_order = list(nx.topological_sort(graph)) if not errors else []
        return WorkflowValidationResult(
            valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
            topological_order=topo_order,
        )

    def _build_graph(self) -> nx.DiGraph:
        graph = nx.DiGraph()
        for node in self.workflow.nodes:
            graph.add_node(node.node_id)
        for node in self.workflow.nodes:
            for upstream in node.depends_on:
                graph.add_edge(upstream, node.node_id)
        return graph

    def _validate_input_bindings(self) -> list[str]:
        errors: list[str] = []
        output_type_index: dict[tuple[str, str], str] = {}
        for node in self.workflow.nodes:
            for output in node.output_bindings:
                output_type_index[(node.node_id, output.output_key)] = output.artifact_type.value

        for node in self.workflow.nodes:
            for binding in node.input_bindings:
                if not binding.source_node_id:
                    continue
                key = (binding.source_node_id, binding.source_output_key or "")
                source_type = output_type_index.get(key)
                if source_type is None:
                    errors.append(
                        f"node={node.node_id} input={binding.input_key} references missing output {key}"
                    )
                    continue
                if source_type != binding.artifact_type.value:
                    errors.append(
                        "node={} input={} expects {} but source {} is {}".format(
                            node.node_id,
                            binding.input_key,
                            binding.artifact_type.value,
                            key,
                            source_type,
                        )
                    )
        return errors
