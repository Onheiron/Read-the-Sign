from read_the_sign import materials
from read_the_sign.fauna import generate_species
from read_the_sign.flora import generate_flora
from read_the_sign.world import World


def test_materials_have_properties_in_range():
    world = World(77)
    mats = materials.planet_materials(world.seed, generate_flora(world), generate_species(world))
    assert len(mats) > 30
    for m in mats:
        assert 1 <= len(m.props) <= 4
        assert all(p in materials.PROPS and 1 <= v <= 9 for p, v in m.props.items())
    assert len({p for m in mats for p in m.props}) >= 12


def test_singular():
    assert materials._singular("moss") == "moss"
    assert materials._singular("bushes") == "bush"
    assert materials._singular("berries") == "berry"
    assert materials._singular("reeds") == "reed"
