from config import Hub, Connection, Map, ZoneType, Graph
import sys
from debug_view import DebugView  # TEMP: remove with debug_view.py


HUB_KEYS = {"zone", "color", "max_drones"}
CONNECTION_KEY = {"max_link_capacity"}


def get_map() -> Map | None:
    """parse a map file into a Map object"""
    line_number: int = 0
    content: str = ""
    nb_drones: int = 0
    start: Hub | None = None
    end: Hub | None = None
    hubs: list[Hub] = []
    connections: list[Connection] = []
    coordinates: set[tuple[int, int]] = set()
    count_start: int = 0
    count_end: int = 0
    count_case: int = 0
    with open(sys.argv[1], "r") as f:
        content = f.read()
    lines = content.splitlines()
    for line_number, line in enumerate(lines, start=1):
        if line.startswith("#") or line.strip() == "":
            continue
        field, sep, body = line.partition(":")
        if not sep or not body or not field:
            raise ValueError(f"line {line_number}: Invalid line(field,"
                             + " separator or data missing)")
        try:
            match field:
                case "nb_drones":
                    if count_case != 0:
                        raise ValueError(
                            f"line {line_number}: it is mandatory to have the"
                            + " number of drones on the first line\n"
                            + "This is the format expected :\n"
                            + "nb_drones: <positive int>")
                    if int(body) <= 0:
                        raise ValueError(
                            "nb_drones needs to be greater than 0")
                    count_case += 1
                    nb_drones = int(body)
                case "start_hub":
                    hub_names = [hub.name for hub in hubs]
                    parts: list[str] = body.split()
                    if parts[0] in hub_names:
                        raise ValueError("hub name already exists")
                    if count_start == 1:
                        raise ValueError(
                            "This is the second declaration of a "
                            + "start_hub in your configuration file")
                    hub = parse_hub(body, ignore_capacity=True)
                    coordinate: tuple[int, int] = (hub.pos_x, hub.pos_y)
                    if coordinate in coordinates:
                        raise ValueError(
                            "Two zones can't have the same coordinates")
                    coordinates.add(coordinate)
                    start = hub
                    hubs.append(hub)
                    count_case += 1
                    count_start += 1
                case "end_hub":
                    hub_names = [hub.name for hub in hubs]
                    parts = body.split()
                    if parts[0] in hub_names:
                        raise ValueError("hub name already exists")
                    if count_end == 1:
                        raise ValueError(
                            "This is the second declaration of a "
                            + "end_hub in your configuration file")
                    hub = parse_hub(body, ignore_capacity=True)
                    coordinate = (hub.pos_x, hub.pos_y)
                    if coordinate in coordinates:
                        raise ValueError(
                            "Two zones can't have the same coordinates")
                    coordinates.add(coordinate)
                    end = hub
                    hubs.append(hub)
                    count_case += 1
                    count_end += 1
                case "hub":
                    hub_names = [hub.name for hub in hubs]
                    parts = body.split()
                    if parts[0] in hub_names:
                        raise ValueError("hub name already exists")
                    hub = parse_hub(body)
                    coordinate = (hub.pos_x, hub.pos_y)
                    if coordinate in coordinates:
                        raise ValueError(
                            "Two zones can't have the same coordinates")
                    hubs.append(hub)
                    coordinates.add(coordinate)
                    count_case += 1
                case "connection":
                    connection = parse_connection(body, hubs)
                    if connection.first_hub == connection.second_hub:
                        raise ValueError(
                            "A connection needs two different hubs")
                    for check in connections:
                        if (check.first_hub == connection.second_hub
                           and check.second_hub == connection.first_hub):
                            raise ValueError(
                                "Double connection, same hubs can only be "
                                + "connected once")
                        if (check.first_hub == connection.first_hub
                           and check.second_hub == connection.second_hub):
                            raise ValueError("This connection already exists")
                    connections.append(connection)
                    count_case += 1
                case _:
                    raise ValueError(f"Invalid field : {field}")
        except ValueError as e:
            print(f"line {line_number} : {e}")
            return None

    if nb_drones == 0:
        raise ValueError("nb_drones missing or equal 0")
    elif start is None:
        raise ValueError("start missing")
    elif end is None:
        raise ValueError("end missing")
    elif len(hubs) == 0:
        raise ValueError("no hubs")
    elif len(connections) == 0:
        raise ValueError("no connections")
    start.max_drones = nb_drones
    end.max_drones = nb_drones
    for hub in hubs:
        hub.actual_nb_drones = 0
    start.actual_nb_drones = nb_drones
    # reversed_connection: Connection
    # for connection in connections:
    #     name = f"{connection.second_hub}-{connection.first_hub}"
    #     first_hub = connection.second_hub
    #     second_hub = connection.first_hub
    #     max_link_capacity = connection.max_link_capacity
    #     actual_nb_drones = connection.actual_nb_drones
    #     reversed_connection = Connection(
    #         name=name, first_hub=first_hub,
    #         second_hub=second_hub, max_link_capacity=max_link_capacity,
    #         actual_nb_drones=actual_nb_drones
    #     )
    #     connections.append(reversed_connection)
    return Map(nb_drones, start, end, hubs, connections)


def parse_metadata(metadata: str) -> dict[str, str]:
    "parse a [key=value,...] block into a dict"
    metadata = metadata.strip()
    if not metadata.startswith("[") or not metadata.endswith("]"):
        raise ValueError("invalid metadata block")
    metadata_dict: dict[str, str] = {}
    for data in metadata[1:-1].split():
        key, sep, value = data.partition("=")
        if not sep or not key or not value:
            raise ValueError(f"invalid metadata part : {data}")
        metadata_dict[key] = value
    return metadata_dict


def parse_hub(line: str, ignore_capacity: bool = False) -> Hub:
    """receives the values of a hub and transforms it into a Hub object"""
    head, sep, rest = line.partition("[")
    values = head.split()
    if len(values) != 3:
        raise ValueError("a hub needs a name and two coordinates")
    metadata = parse_metadata(sep + rest) if sep else {}
    for key in metadata:
        if key not in HUB_KEYS:
            raise ValueError(f"{key} not allowed in this field")
    if not ignore_capacity:
        # in case of classic hub
        if int(metadata.get("max_drones", 1)) <= 0:
            raise ValueError(
                "max_drones field value must be a positive integer")
    return Hub(
            name=values[0],
            pos_x=int(values[1]),
            pos_y=int(values[2]),
            zone=ZoneType(metadata.get("zone", "normal")),
            color=metadata.get("color"),
            max_drones=int(metadata.get("max_drones", 1))
               )


def parse_connection(line: str, hubs: list[Hub]) -> Connection:
    """receives the value of a connection and transforms it into a Connection
      object"""
    head, sep, rest = line.partition("[")
    values = [field.strip() for field in head.split("-")]
    if len(values) != 2:
        raise ValueError("A connection requires two hubs")
    hub_names = [hub.name for hub in hubs]
    for hub in values:
        if hub not in hub_names:
            raise ValueError(f"{hub} is not an existing hub")
    metadata = parse_metadata(sep + rest) if sep else {}
    for key in metadata:
        if key not in CONNECTION_KEY:
            raise ValueError(f"{key} not allowed in this field")
    if int(metadata.get("max_link_capacity", 1)) <= 0:
        raise ValueError(
            "max_link_capacity field value must be a positive integer")
    return Connection(
                    name=f"{values[0]}-{values[1]}",
                    first_hub=values[0],
                    second_hub=values[1],
                    max_link_capacity=int(metadata.get("max_link_capacity", 1))
                     )


def main() -> int:
    try:
        map: Map | None = get_map()
        if map is None:
            return 1
        graph = Graph(map)
        graph.drones = graph.create_drones()
        if map.end.name not in graph.dfs(map.start.name):
            raise ValueError("Unsolvable map : end not reachable from start")
        graph.move_drones(map.start.name, map.end.name)
        # print("MAP AT THE BEGINNING OF THE SIMULATION")
        # print(f"nb_drones : {map.nb_drones}")
        # nb = 1
        # for hub in map.hubs:
        #     print(f"hub {nb}: ", end="")
        #     print(f"{hub.name}, ", end="")
        #     print(f"{hub.pos_x}, ", end="")
        #     print(f"{hub.pos_y}, ", end="")
        #     print(f"{hub.color}, ", end="")
        #     print(f"{hub.max_drones}, ", end="")
        #     print(f"{hub.zone}, ", end="")
        #     print(hub.actual_nb_drones)
        #     nb += 1
        # nb = 1
        # for connection in map.connections:
        #     print(f"connection {nb}: ", end="")
        #     print(f"{connection.first_hub}, ", end="")
        #     print(f"{connection.second_hub}, ", end="")
        #     print(f"{connection.max_link_capacity}")
        #     nb += 1
        view = DebugView(map, graph)  # TEMP
        view.play()  # TEMP
        view.close()  # TEMP
    except (ValueError, AttributeError) as e:
        print(e)
        return 1
    return 0


if __name__ == "__main__":
    main()
