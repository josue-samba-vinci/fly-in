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

    def set_distances(self, source: str) -> dict[str, tuple[float, int]]:
        """sets distances of every node to inf and 0 for the source node"""
        distances: dict[str, tuple[float, int]] = {}
        for node in self.graph:
            distances[node] = (float("inf"), 0)
        distances[source] = (0, 0)
        return distances

    def shortest_path(self, source: str, end: str) -> list[str]:
        """returns the shortest path from source to end"""
        distances: dict[str, tuple[float, int]] = self.set_distances(source)
        pq = [(0, 0, source)]
        heapify(pq)
        best_previous: dict[str, str] = {}
        visited = set()
        while pq:
            current_distance, priority_count, current_node = heappop(pq)
            if current_node in visited:
                continue
            visited.add(current_node)
            for neighbor, distance in self.graph[current_node]:
                non_final_distance = current_distance + distance
                non_final_priority = priority_count
                if self.hubs[neighbor].zone is ZoneType.PRIORITY:
                    non_final_priority = non_final_priority - 1
                new_pair = (non_final_distance, non_final_priority)
                if (new_pair < distances[neighbor]
                   and self.hubs[neighbor].zone is not ZoneType.BLOCKED):
                    distances[neighbor] = new_pair
                    best_previous[neighbor] = current_node
                    heappush(pq, (non_final_distance, non_final_priority, neighbor))
        path: list[str] = []
        path.append(end)
        temp_key = end
        while (temp_key != source):
            temp_key = best_previous[temp_key]
            path.append(temp_key)
        return path[::-1]

    def find_path(self, source: str, end: str) -> list[tuple[str, int]]:
        start: tuple[str, int] = (source, 0)
        pq: list[tuple[int, int, str]] = [(0, 0, source)]
        previous: dict[tuple[str, int], tuple[str, int]] = {}
        visited: set[tuple[str, int]] = set()
        last_reserved: int = max(
            (turn for _, turn in self.occupancy_table), default=0)
        limit: int = last_reserved + 2 * len(self.hubs)
        arrival: tuple[str, int] | None = None

        while pq:
            turn, priority_count, hub = heappop(pq)
            if (hub, turn) in visited:
                continue
            visited.add((hub, turn))
            if hub == end:
                arrival = (hub, turn)
                break
            if turn >= limit:
                continue

            # option 1: wait in the same hub
            if self.check_next_hub(hub, hub, turn):
                if (hub, turn + 1) not in previous:
                    previous[(hub, turn + 1)] = (hub, turn)
                heappush(pq, (turn + 1, priority_count, hub))

            # option 2: move to a neighbour
            for neighbor, cost in self.graph[hub]:
                if not self.check_next_hub(hub, neighbor, turn):
                    continue
                new_count = priority_count
                if self.hubs[neighbor].zone is ZoneType.PRIORITY:
                    new_count -= 1
                if (neighbor, turn + cost) not in previous:
                    previous[(neighbor, turn + cost)] = (hub, turn)
                heappush(pq, (turn + cost, new_count, neighbor))

        if arrival is None:
            raise ValueError("no path found to the end hub")

        path: list[tuple[str, int]] = [arrival]
        while path[-1] != start:
            path.append(previous[path[-1]])
        return path[::-1]

    # def find_path(self, source: str, end: str) -> list[str, int]:
    #     start: tuple[str, int] = (self.map.start.name, 0)
    #     pq: list[tuple[int, int, str]] = [(0, 0, self.map.start.name)]
    #     previous: dict[tuple[str, int], tuple[str, int]] = {}
    #     visited: set[tuple[str, int]] = set()
    #     last_reserved: int = max(
    #         turn for _, turn in self.occupancy_table), default=0)
    #     limit: int = last_reserved + 2 * len(self.hubs)
    #     arrival: tuple[str, int] | None = None
    #
    #     while pq:
    #         turn, priority_count, hub = heappop(pq)
    #         if (hub, turn) in visited:
    #             continue
    #         visited.add((hub, turn))
    #         if hub == self.map.end.name:
    #             arrival = (hub, turn)
    #             break
    #         if turn >= limit:
    #             continue
    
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
    def move_drones(self, start: str, end: str) -> None:
        moves: dict[int, list[str]] = {}
        for drone in self.drones:
            path: list[tuple[str, int]] = self.find_path(start, end)
            # reserve hubs
            for hub, turn in path:
                self.reserve(drone, hub, turn)
            for (hub1, t1), (hub2, _) in zip(path, path[1:]):
                if hub1 == hub2:
                    continue
                self.reserve(drone, self.connections[f"{hub1}-{hub2}"].name, t1 + 1)
                moves.setdefault(t1 + 1, []).append(f"{drone.name}-{hub2}")

            # while hub != self.map.end:
            #     next_hub: str = drone.path[drone.path.index(hub.name) + 1]
            #     if self.check_next_hub(hub.name, next_hub, turn):
            #         cost = self.hubs[next_hub].zone.cost()
            #         self.reserve(drone, self.connections[f"{hub.name}-{next_hub}"].name, turn + 1)
            #         self.reserve(drone, next_hub, turn + cost)
            #         moves.setdefault(turn + 1, []).append(f"{drone.name}-{next_hub}")
            #         turn += cost
            #         hub = self.hubs[next_hub]
            #     else:
            #         self.reserve(drone, hub.name, turn + 1)
            #         turn += 1
        last_turn: int = max(moves, default=0)
        for turn in range(1, last_turn + 1):
            print(f"turn {turn}:")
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
