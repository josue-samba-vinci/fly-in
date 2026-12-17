import sys
from enum import Enum
from heapq import heapify, heappop, heappush

ANSI_COLORS: dict[str, int] = {
    "aliceblue": 231, "antiquewhite": 224, "aqua": 51, "aquamarine": 122,
    "azure": 231, "beige": 230, "bisque": 224, "black": 244,
    "blanchedalmond": 224, "blue": 33, "blueviolet": 92, "brown": 130,
    "burlywood": 180, "cadetblue": 73, "chartreuse": 118, "chocolate": 166,
    "coral": 209, "cornflowerblue": 69, "cornsilk": 230, "crimson": 161,
    "cyan": 51, "darkblue": 18, "darkcyan": 30, "darkgoldenrod": 136,
    "darkgray": 248, "darkgreen": 22, "darkgrey": 248, "darkkhaki": 143,
    "darkmagenta": 90, "darkolivegreen": 239, "darkorange": 208,
    "darkorchid": 98, "darkred": 88, "darksalmon": 174, "darkseagreen": 108,
    "darkslateblue": 60, "darkslategray": 238, "darkslategrey": 238,
    "darkturquoise": 44, "darkviolet": 92,
    "deeppink": 198, "deepskyblue": 39, "dimgray": 242, "dimgrey": 242,
    "dodgerblue": 33, "firebrick": 124, "floralwhite": 231, "forestgreen": 28,
    "fuchsia": 201, "gainsboro": 253, "ghostwhite": 231, "gold": 220,
    "goldenrod": 178, "gray": 244, "green": 34, "greenyellow": 154,
    "grey": 244, "honeydew": 255, "hotpink": 205, "indianred": 167,
    "indigo": 54, "ivory": 231, "khaki": 222, "lavender": 255,
    "lavenderblush": 231, "lawngreen": 118, "lemonchiffon": 230,
    "lightblue": 152, "lightcoral": 210, "lightcyan": 195,
    "lightgoldenrodyellow": 230, "lightgray": 252,
    "lightgreen": 120, "lightgrey": 252, "lightpink": 217, "lightsalmon": 216,
    "lightseagreen": 37, "lightskyblue": 117, "lightslategray": 102,
    "lightslategrey": 102, "lightsteelblue": 152, "lightyellow": 230,
    "lime": 118, "limegreen": 77, "linen": 255, "magenta": 201, "maroon": 52,
    "mediumaquamarine": 79, "mediumblue": 20, "mediumorchid": 134,
    "mediumpurple": 98, "mediumseagreen": 71,
    "mediumslateblue": 99, "mediumspringgreen": 48, "mediumturquoise": 80,
    "mediumvioletred": 162, "midnightblue": 17, "mintcream": 231,
    "mistyrose": 224, "moccasin": 223,
    "navajowhite": 223, "navy": 18, "oldlace": 230, "olive": 100,
    "olivedrab": 64, "orange": 208, "orangered": 202, "orchid": 170,
    "palegoldenrod": 223, "palegreen": 120, "paleturquoise": 159,
    "palevioletred": 168, "papayawhip": 230, "peachpuff": 223, "peru": 173,
    "pink": 218, "plum": 182, "powderblue": 152, "purple": 93, "rainbow": 213,
    "rebeccapurple": 60, "red": 196, "rosybrown": 138, "royalblue": 62,
    "saddlebrown": 94, "salmon": 209, "sandybrown": 215, "seagreen": 29,
    "seashell": 255, "sienna": 130, "silver": 250, "skyblue": 116,
    "slateblue": 62, "slategray": 66, "slategrey": 66, "snow": 231,
    "springgreen": 48, "steelblue": 67, "tan": 180, "teal": 30,
    "thistle": 182, "tomato": 203, "turquoise": 80, "violet": 177,
    "wheat": 223, "white": 231, "whitesmoke": 255, "yellow": 226,
    "yellowgreen": 113,
}


def colorize(text: str, color: str | None) -> str:
    """Color the text of the output

    Args:
    text(str): text to colour
    color(str): color to give to the output

    Returns:
    str: output with the correct color
    """
    code = ANSI_COLORS.get(color or "")
    if code is None or not sys.stdout.isatty():
        return text
    return f"\033[38;5;{code}m{text}\033[0m"


class ZoneType(Enum):
    """Enumerate class that represents every types of zones"""
    NORMAL = "normal"
    BLOCKED = "blocked"
    RESTRICTED = "restricted"
    PRIORITY = "priority"

    def cost(self) -> int:
        """Get the cost of a zone

        Returns:
            int: 2 if it is a restricted zone, 1 otherwise
        """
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
        """Initialize a new hub instance

        Args:
        name (str): Name of the hub.
        pos_x (int): position on the X axis.
        pos_y (int): position on the Y axis.
        pos_x (int): position on the X axis.
        zone (ZoneType): zone type, can be normal, priority, restricted or
                         blocked.
        color (str): color of the hub, set by default to black.
        max_drones (int): max number that the hub can support simultaneously.
        actual_nb_drones (int): number of drones at a given turn on the hub
        """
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
        """Initialize a new connection instance

        Args:
        name (str): Name of the connection.
        first_hub (str): Name of the first hub of the connexion.
        first_hub (str): Name of the second hub of the connexion.
        max_link_capacity (int): maximum number of drones on the connection.
        actual_nb_drones (int): number of drones at a given turn on the hub
        """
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

        """Initialize a new drone instance

        Args:
        name (str): Name of the drone.
        actual_hub (str): actual hub the drone is on.
        id (str): Unique id of the hub.
        path (list[str]): path from the source towards the end.
        destination (Hub): hub where the drone needs to end.
        turns_left (int): number of turns before the drone reaches the end.
        """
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

        """Initialize a new drone instance

        Args:
        nb_drones (int): total number of drones on the map.
        start (Hub): hub where every drone starts.
        end (Hub): hub where every drone needs to end.
        hubs (list[Hub]): list of every hubs on the map.
        connections (list[Connection]): list of every connection on the map.
        turns_count (int): track number of turns needed to every drone to
                           reach the end.
        """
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
            self.connections[
                f"{connection.first_hub}-{connection.second_hub}"] = connection
            self.connections[
                f"{connection.second_hub}-{connection.first_hub}"] = connection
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
        """set distances of every hub to inf and 0 for the source hub

        Args:
        source (str): name of the source hub

        Returns:
        dict[str, tuple[float, int]]: dict containing every hub linked to
                                      its distance from the source and the
                                      number of times he passes in a priority
                                      zone
        """
        distances: dict[str, tuple[float, int]] = {}
        for hub in self.graph:
            distances[hub] = (float("inf"), 0)
        distances[source] = (0, 0)
        return distances

    def shortest_path(self, source: str, end: str) -> list[str]:
        """find the shortest path from source to end

        Args:
        source (str): name of the source hub
        end (str): name of the end hub

        Returns:
        list[str]: list containing the most optimal path for a given map from
                   source to end.
        """
        distances: dict[str, tuple[float, int]] = self.set_distances(source)
        pq: list[tuple[int, int, str]] = [(0, 0, source)]
        heapify(pq)
        best_previous: dict[str, str] = {}
        visited = set()
        while pq:
            current_distance, non_priority_count, current_hub = heappop(pq)
            if current_hub in visited:
                continue
            visited.add(current_hub)
            for neighbor, cost in self.graph[current_hub]:
                non_final_distance = current_distance + cost
                non_final_priority = non_priority_count
                if self.hubs[neighbor].zone is ZoneType.PRIORITY:
                    non_final_priority = non_final_priority - 1
                new_pair = (non_final_distance, non_final_priority)
                if (new_pair < distances[neighbor]
                   and self.hubs[neighbor].zone is not ZoneType.BLOCKED):
                    distances[neighbor] = new_pair
                    best_previous[neighbor] = current_hub
                    heappush(
                        pq, (non_final_distance, non_final_priority, neighbor))
        path: list[str] = []
        path.append(end)
        temp_key = end
        while (temp_key != source):
            temp_key = best_previous[temp_key]
            path.append(temp_key)
        return path[::-1]

    def find_path(self, source: str, end: str) -> list[tuple[str, int]]:
        """
        Organise the position of a drone at every turn

        Args:
        source(str): name of the source hub
        end(str): name of the end hub

        Returns:
        list[tuple[str, int]]: optimal path of the drone in time
        """
        start: tuple[str, int] = (source, 0)
        pq: list[tuple[int, int, str]] = [(0, 0, source)]
        previous: dict[tuple[str, int], tuple[str, int]] = {}
        visited: set[tuple[str, int]] = set()
        last_reserved: int = max(
            (turn for _, turn in self.occupancy_table), default=0)
        limit: int = last_reserved + 2 * len(self.hubs)
        arrival: tuple[str, int] | None = None
        while pq:
            turn, non_priority_count, hub = heappop(pq)
            if (hub, turn) in visited:
                continue
            visited.add((hub, turn))
            if hub == end:
                arrival = (hub, turn)
                break
            if turn >= limit:
                continue
            if self.check_next_hub(hub, hub, turn):
                if (hub, turn + 1) not in previous:
                    previous[(hub, turn + 1)] = (hub, turn)
                heappush(pq, (turn + 1, non_priority_count, hub))
            for neighbor, cost in self.graph[hub]:
                if not self.check_next_hub(hub, neighbor, turn):
                    continue
                new_count = non_priority_count
                if self.hubs[neighbor].zone is not ZoneType.PRIORITY:
                    new_count += 1
                if (neighbor, turn + cost) not in previous:
                    previous[(neighbor, turn + cost)] = (hub, turn)
                heappush(pq, (turn + cost, new_count, neighbor))
        if arrival is None:
            raise ValueError("no path found to the end hub")
        path: list[tuple[str, int]] = [arrival]
        while path[-1] != start:
            path.append(previous[path[-1]])
        return path[::-1]

    def dfs(self, source: str, visited: list[str] | None = None) -> list[str]:
        """Return every hub reachable from name

        Args:
        name(str): name of the hub where we start the search
        visited(list[str]): list of every hub visited

        Returns
        list[str]: list of every hub visited from the source hub"""
        if visited is None:
            visited = []
        visited.append(source)
        for neighbour, _ in self.graph[source]:
            if (neighbour not in visited and
               self.hubs[neighbour].zone is not ZoneType.BLOCKED):
                self.dfs(neighbour, visited)
        return visited

    def create_drones(self) -> list[Drone]:
        """Create a list of the drones contained in the map

        Returns:
        list[Drone]: list of drones contained in the map with unique id
        """
        drones: list[Drone] = []
        for i in range(1, self.map.nb_drones + 1):
            drones.append(Drone(f"D{i}", self.map.start, i, self.shortest_path(
                self.map.start.name, self.map.end.name)))
        return drones

    def space_left_in_hub(self, hub_name: str, turn: int) -> bool:
        """Checks if there is place left inside a hub

        Args:
        hub_name(str): hub where we check if there is still space left
        turn(int): turn at which we check the space left

        Returns:
        bool: False if there is no place in the hub at the given turn,
        otherwise True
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

        Args:
        hub(str): name of the first hub on the connection
        next_hub(str): name of the second hub on the connection
        turn(int): turn at which we check the space left

        Returns:
        bool: False if there is no place on the connection at the given turn,
        otherwise True
        """
        connection: str = f"{hub}-{next_hub}"
        if connection not in self.connections:
            raise ValueError(f"{hub}-{next_hub} connection doesn't exist")
        if (len(self.occupancy_table.get((
            self.connections[connection].name, turn), [])) >=
           self.connections[f"{hub}-{next_hub}"].max_link_capacity):
            return False
        return True

    def check_next_hub(
            self, hub_name: str, next_hub_name: str, turn: int) -> bool:
        """Checks if a drone can move to the a specific hub on a determined
        turn

        Args:
        hub_name(str): hub the drone comes from
        next_hub_name(str): hub the drone wants to go to
        turn(int): turn at which we check the space left

        Returns:
        False the drone can't access, True if it can
        """
        cost = self.hubs[next_hub_name].zone.cost()
        if hub_name == next_hub_name:
            return self.space_left_in_hub(next_hub_name, turn + 1)
        if self.hubs[next_hub_name].zone is ZoneType.BLOCKED:
            return False
        if not self.space_left_on_connection(
             hub_name, next_hub_name, turn + 1):
            return False
        if not self.space_left_in_hub(next_hub_name, turn + cost):
            return False
        return True

    def reserve(self, drone: Drone, hub: str, turn: int) -> None:
        """reserves the path of a drone inside the occupancy table

        Args:
        drone(Drone): drone that is going to reserve the hub
        hub(str): hub that is going to be reserved
        turn(int): turn at which the hub is going to be reserved by the drone
        """
        self.occupancy_table.setdefault((hub, turn), []).append(drone)

    def end_of_simulation(self) -> bool:
        """Checks if all drones have reached the end hub

        Returns:
        True if all drones have reached the end hub, false otherwise"""
        return all(
            drone.actual_hub == self.map.end
            for drone in self.drones
        )

    def hub_status(self, turn: int) -> None:
        """Prints the number of drones inside every hub at a given turn

        Args:
        turn(int): turn at which we want the info of the hub"""
        output: list[str] = []
        for hub in self.hubs.values():
            if hub.name == self.map.end.name:
                actual: int = 0
                for t in range(turn + 1):
                    actual += len(self.occupancy_table.get((hub.name, t), []))
            else:
                actual = len(self.occupancy_table.get((hub.name, turn), []))
            output.append(f"{hub.name} : {actual}/{hub.max_drones}")
        print(" | ".join(output))

    def move_drones(self, start: str, end: str) -> None:
        """Get the path of every drone, reserve hubs and drones, colorize
        and display the output of every movement made by each drone

        Args:
        start(str): hub where every drone needs to start the simulation
        end(str): hub where every drone needs to end the simulation
        """
        moves: dict[int, list[str]] = {}
        for drone in self.drones:
            path: list[tuple[str, int]] = self.find_path(start, end)
            print(f"{drone.name} : {path}")
            for hub, turn in path:
                self.reserve(drone, hub, turn)
            for (hub1, t1), (hub2, t2) in zip(path, path[1:]):
                if hub1 == hub2:
                    continue
                connection: str = self.connections[f"{hub1}-{hub2}"].name
                self.reserve(drone, connection, t1 + 1)
                arrival: str = colorize(f"{drone.name}-{hub2}",
                                        self.hubs[hub2].color)
                if t2-t1 > 1:
                    moves.setdefault(t1 + 1, []).append(
                        f"{drone.name}-{connection}")
                    moves.setdefault(t2, []).append(arrival)
                else:
                    moves.setdefault(t1 + 1, []).append(arrival)
        last_turn: int = max(moves, default=0)
        for turn in range(1, last_turn + 1):
            print(" ".join(moves.get(turn, [])))
            self.hub_status(turn)
