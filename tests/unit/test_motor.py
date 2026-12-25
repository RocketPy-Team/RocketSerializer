from bs4 import BeautifulSoup

from rocketserializer.components.motor import search_motor

ROCKET = """
<openrocket>
  <rocket>
    <motorconfiguration configid="flown"/>
    <subcomponents><stage><subcomponents>
      <bodytube><motormount/></bodytube>
      <innertube><motormount>
        <motor configid="other"><diameter>0.054</diameter><length>0.3</length></motor>
      </motormount></innertube>
      <innertube><motormount>
        <motor configid="other"><diameter>0.075</diameter><length>0.5</length></motor>
        <motor configid="flown"><diameter>0.098</diameter><length>0.7</length></motor>
      </motormount></innertube>
    </subcomponents></stage></subcomponents>
  </rocket>
  <simulation><conditions><configid>flown</configid></conditions>
    <databranch types="Time,Motor mass">
      <datapoint>0,3</datapoint><datapoint>1,1</datapoint>
    </databranch>
  </simulation>
</openrocket>
"""


def test_motor_geometry_comes_from_the_simulated_motor():
    bs = BeautifulSoup(ROCKET, features="xml")
    motor = search_motor(bs, bs.find_all("datapoint"), ["Time", "Motor mass"])
    assert motor["grain_initial_height"] == 0.7
    assert motor["grain_outer_radius"] == 0.049


def test_first_motor_is_used_if_the_simulated_one_is_unknown():
    bs = BeautifulSoup(ROCKET, features="xml")
    bs.find("configid").decompose()
    motor = search_motor(bs, bs.find_all("datapoint"), ["Time", "Motor mass"])
    assert motor["grain_initial_height"] == 0.3
