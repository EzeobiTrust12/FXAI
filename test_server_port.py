import server


def test_port_default_resolves_to_8080():
    assert server.resolve_port([]) == 8080
    assert server.resolve_port(["--port", "8080"]) == 8080
