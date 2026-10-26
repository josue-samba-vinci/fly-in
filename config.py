from enum import Enum
from heapq import heapify, heappop, heappush


class ZoneType(Enum):
    """Enumerate class that represents every types of zones"""
    NORMAL = "normal"
    BLOCKED = "blocked"
    RESTRICTED = "restricted"
    PRIORITY = "priority"

    def cost(self) -> int:
        return 2 if self is ZoneType.RESTRICTED else 1


class Hub():
    """Class representing a hub inside a map"""
    def __init__(self,
                 name: str,
                 pos_x: int,
                 pos_y: int,
                 zone: ZoneType = ZoneType.NORMAL,
                 color: str | None = None,
                 max_drones: int = 1,
                 actual_nb_drones: int = 0
                 ) -> None:

        self.name = name
        self.pos_x = pos_x
        self.pos_y = pos_y
        self.zone = zone
        self.color = color
        self.max_drones = max_drones
        self.actual_nb_drones = actual_nb_drones


class Connection():
    """Class representing a connection inside a map"""
    def __init__(self,
                 name: str,
                 first_hub: str,
                 second_hub: str,
                 max_link_capacity: int = 1,
                 actual_nb_drones: int = 0) -> None:

        self.name = name
        self.first_hub = first_hub
        self.second_hub = second_hub
        self.max_link_capacity = max_link_capacity
        self.actual_nb_drones = actual_nb_drones


class Drone():
    """Class representing a drone inside a map"""
    def __init__(self,
                 name: str,
                 actual_hub: Hub,
                 id: int,
                 path: list[str],
                 destination: Hub | None = None,
                 turns_left: int = 0
                 ) -> None:

        self.name = name
        self.actual_hub = actual_hub
        self.id = id
        self.path = path
        self.destination = destination
        self.turns_left = turns_left


class Map():
    """Class representing the map"""
    def __init__(self,
                 nb_drones: int,
                 start: Hub,
                 end: Hub,
                 hubs: list[Hub] = [],
                 connections: list[Connection] = [],
                 turn_count: int = 0) -> None:

        self.nb_drones = nb_drones
        self.start = start
        self.end = end
        self.hubs = hubs
        self.connections = connections
        self.turn_count = turn_count


class Graph():
    """Class representing the graph (map + drones)"""
    def __init__(self, map: Map) -> None:
        self.map = map
        self.hubs: dict[str, Hub] = {
            hub.name: hub for hub in map.hubs
            }
        self.connections: dict[str, Connection] = {}
        for connection in map.connections:
            self.connections[f"{connection.first_hub}-{connection.second_hub}"] = connection
            self.connections[f"{connection.second_hub}-{connection.first_hub}"] = connection
        self.graph: dict[str, list[tuple[str, int]]] = {
            name: [] for name in self.hubs
            }
        self.drones: list[Drone] = []
        for connection in map.connections:
            self.graph[connection.first_hub].append(
                (connection.second_hub,
                 self.hubs[connection.second_hub].zone.cost()))
            self.graph[connection.second_hub].append(
                (connection.first_hub,
                 self.hubs[connection.first_hub].zone.cost()))
        self.occupancy_table: dict[tuple[str, int], list[Drone]] = {}

    def set_distances(self, source: str) -> dict[str, float]:
        """sets distances of every node to inf and 0 for the source node"""
        distances = {node: float("inf") for node in self.graph}
        distances[source] = 0
        return distances

    def shortest_path(self, source: str, end: str) -> list[str]:
        """returns the shortest path from source to end"""
        distances: dict[str, float] = self.set_distances(source)
        pq = [(0, source)]
        heapify(pq)
        best_previous: dict[str, str] = {}
        visited = set()
        while pq:
            current_distance, current_node = heappop(pq)
            if current_node in visited:
                continue
            visited.add(current_node)
            for neighbor, distance in self.graph[current_node]:
                non_final_distance = current_distance + distance
                if (non_final_distance < distances[neighbor]
                   and self.hubs[neighbor].zone is not ZoneType.BLOCKED):
                    distances[neighbor] = non_final_distance
                    best_previous[neighbor] = current_node
                    heappush(pq, (non_final_distance, neighbor))
        path: list[str] = []
        path.append(end)
        temp_key = end
        while (temp_key != source):
            temp_key = best_previous[temp_key]
            path.append(temp_key)
        return path[::-1]

    def dfs(self, name: str, visited: list[str] | None = None) -> list[str]:
        """returns every hub reachable from name"""
        if visited is None:
            visited = []
        visited.append(name)
        for neighbour, _ in self.graph[name]:
            if (neighbour not in visited and
               self.hubs[neighbour].zone is not ZoneType.BLOCKED):
                self.dfs(neighbour, visited)
        return visited

    def create_drones(self) -> list[Drone]:
        """returns a list of drones contained in the map"""
        drones: list[Drone] = []
        for i in range(1, self.map.nb_drones + 1):
            drones.append(Drone(f"D{i}", self.map.start, i, self.shortest_path(self.map.start.name, self.map.end.name)))
        return drones

    def space_left_in_hub(self, hub_name: str, turn: int) -> bool:
        """Checks if there is place left inside a hub
            returns False if not True if there is still place
            in the hub
        """
        if hub_name not in self.hubs:
            raise ValueError(f"{hub_name} hub doesn't exist")
        if (hub_name == self.map.start.name
           or hub_name == self.map.end.name):
            return True
        if (len(self.occupancy_table.get((hub_name, turn), [])) >=
           self.hubs[hub_name].max_drones):
            return False
        return True

    def space_left_on_connection(
            self, hub: str, next_hub: str, turn: int) -> bool:
        """Checks if there is place left inside a connection
            returns False if not True if there is still place
            on the connection
        """
        connection: str = f"{hub}-{next_hub}"
        if connection not in self.connections:
            raise ValueError(f"{hub}-{next_hub} connection doesn't exist")
        if (len(self.occupancy_table.get((self.connections[connection].name, turn), [])) >=
           self.connections[f"{hub}-{next_hub}"].max_link_capacity):
            return False
        return True

    def check_next_hub(self, hub_name: str, next_hub_name: str, turn: int) -> bool:
        """Checks if a drone can move to the a specific hub on a determined
        turn returns False the drone can't access, True if it can
        """
        cost = self.hubs[next_hub_name].zone.cost()
        if hub_name == next_hub_name:
            return self.space_left_in_hub(next_hub_name, turn + 1)
        if self.hubs[next_hub_name].zone is ZoneType.BLOCKED:
            return False
        if not self.space_left_on_connection(hub_name, next_hub_name, turn + 1):
            return False
        if not self.space_left_in_hub(next_hub_name, turn + cost):
            return False
        return True

    def reserve(self, drone: Drone, key: str, turn: int) -> None:
        self.occupancy_table.setdefault((key, turn), []).append(drone)

    def end_of_simulation(self) -> bool:
        """Checks if all drones have reached the end hub"""
        # for drone in self.drones:
        #     if drone.actual_hub == self.map.end:
        #         return True
        #     return True
        return all(
            drone.actual_hub == self.map.end
            for drone in self.drones
        )

    # self.occupancy_table: dict[tuple[str, int], list[Drone]] = {}
    def move_drones(self) -> None:
        moves: dict[int, list[str]] = {}
        cost: int = 0
        hub: Hub
        for drone in self.drones:
            hub = self.map.start
            turn: int = 0
            print(turn)
            self.reserve(drone, hub.name, 0)
            while hub != self.map.end:
                next_hub: str = drone.path[drone.path.index(drone.actual_hub.name) + 1]
                if self.check_next_hub(hub.name, next_hub, turn):
                    cost = self.hubs[next_hub].zone.cost()
                    self.reserve(drone, self.connections[f"{hub.name}-{next_hub}"].name, turn + 1)
                    self.reserve(drone, next_hub, turn + cost)
                    moves.setdefault(turn + 1, []).append(f"{drone.name}-{next_hub}")
                    turn += cost
                    hub = self.hubs[next_hub]
                else:
                    self.reserve(drone, hub.name, turn + 1)
                    turn += 1
        last_turn: int = max(moves, default=0)
        for turn in range(1, last_turn + 1):
            print(" ".join(moves.get(turn, [])))

        # while not self.end_of_simulation():
        #     turn += 1
        #     print(f"turn {turn} : ")
        #     for drone in self.drones:
        #         if drone.actual_hub != self.map.end:
        #             if (self.space_left_on_connection(drone.actual_hub.name, drone.path[drone.path.index(drone.actual_hub.name)+1])
        #                and self.space_left_in_hub(drone.path[drone.path.index(drone.actual_hub.name)+1])):
        #                 drone.actual_hub.actual_nb_drones -= 1
        #                 # print(drone.actual_hub.zone.name)
        #                 self.occupancy_table.setdefault((drone.actual_hub.name, turn), []).append(drone)
        #                 drone.actual_hub = self.hubs[drone.path[drone.path.index(drone.actual_hub.name)+1]]
        #                 drone.actual_hub.actual_nb_drones += 1
        #                 # print(drone.actual_hub.actual_nb_drones)
        #                 print(f"{drone.name}-{drone.actual_hub.name}")
        # for hub in self.map.hubs:
        #     for i in range(1, turn + 1):
        #         drone_list = self.occupancy_table.get((hub.name, i), [])
        #         print(f"turn {i} for {hub.name}")
        #         for drone in drone_list:
        #             print(drone.name)
