from collections import deque

class FlowEdge:
    """Edge data structure for flow network graph."""
    def __init__(self, source_node, target_node, next_edge, capacity):
        self.source_node = source_node
        self.target_node = target_node
        self.next_edge = next_edge
        self.capacity = capacity
        self.current_flow = 0

class FlowNetwork:
    """Network flow graph structure."""
    def __init__(self, num_vertices):
        self.edges_list = []
        self.head_edges = [-1] * num_vertices

    def insert_edge(self, from_node, to_node, forward_cap, backward_cap):
        """Add a bidirectional edge to the graph."""
        # Add forward edge
        forward_edge = FlowEdge(from_node, to_node, self.head_edges[from_node], forward_cap)
        self.edges_list.append(forward_edge)
        self.head_edges[from_node] = len(self.edges_list) - 1

        # Add backward edge
        backward_edge = FlowEdge(to_node, from_node, self.head_edges[to_node], backward_cap)
        self.edges_list.append(backward_edge)
        self.head_edges[to_node] = len(self.edges_list) - 1

    def label_reachable_nodes(self, source_vertex):
        """Label nodes reachable from the source vertex."""
        vertex_count = len(self.head_edges)
        self.node_labels = [1] * vertex_count
        visit_queue = deque()
        self.node_labels[source_vertex] = 0
        visit_queue.append(source_vertex)

        while len(visit_queue) > 0:
            current_vertex = visit_queue.popleft()
            edge_idx = self.head_edges[current_vertex]

            while edge_idx >= 0:
                current_edge = self.edges_list[edge_idx]
                remaining_capacity = current_edge.capacity - current_edge.current_flow

                if remaining_capacity > 0 and self.node_labels[current_edge.target_node] == 1:
                    self.node_labels[current_edge.target_node] = 0
                    visit_queue.append(current_edge.target_node)

                edge_idx = current_edge.next_edge

    def compute_maximum_flow(self, source_vertex, sink_vertex):
        """Compute maximum flow using Edmonds-Karp algorithm."""
        total_flow = 0
        iteration_count = 0

        while True:
            # BFS to find augmenting path
            search_queue = deque()
            search_queue.append(source_vertex)

            vertex_count = len(self.head_edges)
            self.parent_edges = [-1] * vertex_count
            self.parent_edges[source_vertex] = -2

            # Perform breadth-first search
            while len(search_queue) > 0 and self.parent_edges[sink_vertex] == -1:
                current_vertex = search_queue.popleft()
                edge_idx = self.head_edges[current_vertex]

                while edge_idx >= 0:
                    current_edge = self.edges_list[edge_idx]
                    remaining_capacity = current_edge.capacity - current_edge.current_flow

                    if remaining_capacity > 0 and self.parent_edges[current_edge.target_node] == -1:
                        self.parent_edges[current_edge.target_node] = edge_idx
                        search_queue.append(current_edge.target_node)

                    edge_idx = current_edge.next_edge

            # If no augmenting path found, exit
            if self.parent_edges[sink_vertex] == -1:
                break

            # Calculate minimum capacity along augmenting path
            max_push_flow = 1 << 30
            current_vertex = sink_vertex

            while current_vertex != source_vertex:
                edge_obj = self.edges_list[self.parent_edges[current_vertex]]
                available_capacity = edge_obj.capacity - edge_obj.current_flow
                max_push_flow = min(max_push_flow, available_capacity)
                current_vertex = edge_obj.source_node

            # Update flow along the path
            current_vertex = sink_vertex
            while current_vertex != source_vertex:
                edge_obj = self.edges_list[self.parent_edges[current_vertex]]
                edge_obj.current_flow += max_push_flow
                reverse_edge_idx = self.parent_edges[current_vertex] ^ 1
                self.edges_list[reverse_edge_idx].current_flow -= max_push_flow
                current_vertex = edge_obj.source_node

            iteration_count += 1
            print(f"Iteration {iteration_count}, pushed flow = {max_push_flow}, total flow = {total_flow}")
            total_flow += max_push_flow

        return total_flow
