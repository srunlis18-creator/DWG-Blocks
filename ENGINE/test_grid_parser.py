from grid_parser import parse_grid_expression, cumulative_grid_coordinates

def test_repeated_grid_spacing():
    bays = parse_grid_expression("2@5m + 4@6m + 2@5m")
    assert bays == [5000, 5000, 6000, 6000, 6000, 6000, 5000, 5000]
    assert cumulative_grid_coordinates(bays)[-1] == 44000

def test_mm_expression():
    assert parse_grid_expression("3@9000", "mm") == [9000, 9000, 9000]
