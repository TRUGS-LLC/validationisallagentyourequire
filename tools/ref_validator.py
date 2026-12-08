"""Reference validator copied verbatim from TRUGS_PROTOCOL/SPEC_validation.md
(TRUGS-LLC/TRUGS, Apache-2.0, see vendor/trugs/LICENSE). Not a substitute for `trug validate`."""
"""TRUGS v1.0.0 Validator - Complete Reference Implementation"""

from typing import Dict, List, Set


# Metric prefix values (Rule 4 and Rule 9)
METRIC_VALUES = {
    "YOTTA": 1e24, "ZETTA": 1e21, "EXA": 1e18, "PETA": 1e15,
    "TERA": 1e12, "GIGA": 1e9, "MEGA": 1e6, "KILO": 1e3,
    "HECTO": 1e2, "DEKA": 1e1, "BASE": 1e0, "DECI": 1e-1,
    "CENTI": 1e-2, "MILLI": 1e-3, "MICRO": 1e-6, "NANO": 1e-9,
    "PICO": 1e-12, "FEMTO": 1e-15, "ATTO": 1e-18,
    "ZEPTO": 1e-21, "YOCTO": 1e-24
}

# Extension property mappings (Rule 8)
EXTENSION_PROPERTIES = {
    'typed': ['type_info'],
    'scoped': ['scope_id']
}


class ValidationError(Exception):
    """TRUG validation error"""
    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(f"[{code}] {message}")


class TrugValidator:
    """Complete TRUGS v1.0.0 validator"""

    def __init__(self, graph: dict):
        self.graph = graph
        self.errors: List[Dict[str, str]] = []

    def validate(self) -> bool:
        """Run all 9 validation rules.

        Returns:
            True if valid, False if errors found
        """
        self.errors = []

        # Rule 1: Node ID Uniqueness
        self._validate_unique_ids()

        # Rule 2: Edge ID Validity
        self._validate_edge_references()

        # Rule 3: Hierarchy Consistency
        self._validate_hierarchy_consistency()

        # Rule 4: Metric Level Ordering
        self._validate_metric_ordering()

        # Rule 5: Dimension Declaration
        self._validate_dimension_declarations()

        # Rule 6: Required Fields Present
        self._validate_required_fields()

        # Rule 7: Field Type Correctness
        self._validate_field_types()

        # Rule 8: Extension Declaration
        self._validate_extension_declarations()

        # Rule 9: Metric Level Format
        self._validate_metric_format()

        return len(self.errors) == 0

    def _add_error(self, code: str, message: str):
        """Add validation error"""
        self.errors.append({"code": code, "message": message})

    def _validate_unique_ids(self):
        """Rule 1: Node ID Uniqueness"""
        node_ids = []
        for node in self.graph.get('nodes', []):
            node_id = node.get('id')
            if node_id in node_ids:
                self._add_error('DUPLICATE_NODE_ID', f"Duplicate node ID: '{node_id}'")
            node_ids.append(node_id)

    def _validate_edge_references(self):
        """Rule 2: Edge ID Validity"""
        node_ids = {node['id'] for node in self.graph.get('nodes', [])}

        for i, edge in enumerate(self.graph.get('edges', [])):
            from_id = edge.get('from_id')
            to_id = edge.get('to_id')

            if from_id not in node_ids:
                self._add_error('INVALID_EDGE_REFERENCE',
                    f"Edge {i}: from_id '{from_id}' references non-existent node")
            if to_id not in node_ids:
                self._add_error('INVALID_EDGE_REFERENCE',
                    f"Edge {i}: to_id '{to_id}' references non-existent node")

    def _validate_hierarchy_consistency(self):
        """Rule 3: Hierarchy Consistency"""
        nodes_by_id = {n['id']: n for n in self.graph.get('nodes', [])}

        for node in self.graph.get('nodes', []):
            node_id = node.get('id')
            parent_id = node.get('parent_id')
            contains = node.get('contains', [])

            # Check parent reference
            if parent_id is not None:
                if parent_id not in nodes_by_id:
                    self._add_error('INCONSISTENT_HIERARCHY',
                        f"Node '{node_id}': parent_id '{parent_id}' references non-existent node")
                else:
                    parent = nodes_by_id[parent_id]
                    if node_id not in parent.get('contains', []):
                        self._add_error('INCONSISTENT_HIERARCHY',
                            f"Node '{node_id}': parent '{parent_id}' doesn't list it in contains[]")

            # Check child references
            for child_id in contains:
                if child_id not in nodes_by_id:
                    self._add_error('INCONSISTENT_HIERARCHY',
                        f"Node '{node_id}': contains[] references non-existent node '{child_id}'")
                else:
                    child = nodes_by_id[child_id]
                    if child.get('parent_id') != node_id:
                        self._add_error('INCONSISTENT_HIERARCHY',
                            f"Node '{node_id}': child '{child_id}' has wrong parent_id")

    def _validate_metric_ordering(self):
        """Rule 4: Metric Level Ordering"""
        nodes_by_id = {n['id']: n for n in self.graph.get('nodes', [])}

        for node in self.graph.get('nodes', []):
            node_id = node.get('id')
            parent_id = node.get('parent_id')

            if parent_id and parent_id in nodes_by_id:
                parent = nodes_by_id[parent_id]

                if parent.get('dimension') == node.get('dimension'):
                    try:
                        parent_val = self._parse_metric_level(parent['metric_level'])
                        child_val = self._parse_metric_level(node['metric_level'])

                        if parent_val < child_val:
                            self._add_error('INVALID_METRIC_ORDERING',
                                f"Node '{node_id}': child metric exceeds parent metric")
                    except ValueError:
                        pass  # Caught by Rule 9

    def _validate_dimension_declarations(self):
        """Rule 5: Dimension Declaration"""
        declared_dims = set(self.graph.get('dimensions', {}).keys())

        for node in self.graph.get('nodes', []):
            node_id = node.get('id')
            dimension = node.get('dimension')

            if dimension and dimension not in declared_dims:
                self._add_error('UNDECLARED_DIMENSION',
                    f"Node '{node_id}': dimension '{dimension}' not declared")

    def _validate_required_fields(self):
        """Rule 6: Required Fields Present"""
        # Root fields
        root_fields = ['name', 'version', 'type', 'dimensions', 'capabilities', 'nodes', 'edges']
        for field in root_fields:
            if field not in self.graph:
                self._add_error('MISSING_REQUIRED_FIELD',
                    f"Graph root: missing required field '{field}'")

        # Node fields
        node_fields = ['id', 'type', 'properties', 'parent_id', 'contains', 'metric_level', 'dimension']
        for node in self.graph.get('nodes', []):
            node_id = node.get('id', '<unknown>')
            for field in node_fields:
                if field not in node:
                    self._add_error('MISSING_REQUIRED_FIELD',
                        f"Node '{node_id}': missing required field '{field}'")

        # Edge fields
        edge_fields = ['from_id', 'to_id', 'relation']
        for i, edge in enumerate(self.graph.get('edges', [])):
            for field in edge_fields:
                if field not in edge:
                    self._add_error('MISSING_REQUIRED_FIELD',
                        f"Edge {i}: missing required field '{field}'")

    def _validate_field_types(self):
        """Rule 7: Field Type Correctness"""
        # Check root types
        if 'name' in self.graph and not isinstance(self.graph['name'], str):
            self._add_error('INVALID_FIELD_TYPE', "Graph 'name' must be string")
        if 'version' in self.graph and not isinstance(self.graph['version'], str):
            self._add_error('INVALID_FIELD_TYPE', "Graph 'version' must be string")

        # Check node types
        for node in self.graph.get('nodes', []):
            node_id = node.get('id', '<unknown>')

            if 'id' in node and not isinstance(node['id'], str):
                self._add_error('INVALID_FIELD_TYPE', f"Node '{node_id}': 'id' must be string")
            if 'properties' in node and not isinstance(node['properties'], dict):
                self._add_error('INVALID_FIELD_TYPE', f"Node '{node_id}': 'properties' must be object")
            if 'contains' in node and not isinstance(node['contains'], list):
                self._add_error('INVALID_FIELD_TYPE', f"Node '{node_id}': 'contains' must be array")

    def _validate_extension_declarations(self):
        """Rule 8: Extension Declaration"""
        declared = set(self.graph.get('capabilities', {}).get('extensions', []))

        for node in self.graph.get('nodes', []):
            node_id = node.get('id', '<unknown>')
            props = node.get('properties', {})

            for ext_name, prop_keys in EXTENSION_PROPERTIES.items():
                for prop_key in prop_keys:
                    if prop_key in props and ext_name not in declared:
                        self._add_error('UNDECLARED_EXTENSION',
                            f"Node '{node_id}': extension '{ext_name}' not declared")

    def _validate_metric_format(self):
        """Rule 9: Metric Level Format"""
        for node in self.graph.get('nodes', []):
            node_id = node.get('id', '<unknown>')
            metric_level = node.get('metric_level')

            if not metric_level:
                continue

            parts = metric_level.split('_', 1)
            if len(parts) < 2:
                self._add_error('INVALID_METRIC_FORMAT',
                    f"Node '{node_id}': metric_level must be PREFIX_NAME")
                continue

            prefix = parts[0]
            if prefix not in METRIC_VALUES:
                self._add_error('INVALID_METRIC_FORMAT',
                    f"Node '{node_id}': invalid metric prefix '{prefix}'")

    def _parse_metric_level(self, level_name: str) -> float:
        """Parse metric level to numeric value"""
        prefix = level_name.split('_')[0]
        if prefix not in METRIC_VALUES:
            raise ValueError(f"Invalid prefix: {prefix}")
        return METRIC_VALUES[prefix]

    def get_errors(self) -> List[Dict[str, str]]:
        """Get all validation errors"""
        return self.errors

    def print_errors(self):
        """Print all validation errors"""
        if not self.errors:
            print("✅ Valid TRUG - all 9 rules passed")
            return

        print(f"❌ Invalid TRUG - {len(self.errors)} error(s) found:")
        for error in self.errors:
            print(f"  [{error['code']}] {error['message']}")


# Usage example
if __name__ == "__main__":
    import json

    # Example: Validate a TRUG file
    with open('graph.json', 'r') as f:
        graph = json.load(f)

    validator = TrugValidator(graph)
    if validator.validate():
        print("✅ Valid TRUG")
    else:
        validator.print_errors()
