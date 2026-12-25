import logging
from pathlib import Path
from zipfile import ZipFile, is_zipfile

from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


def read_ork_file(ork_path: Path) -> str:
    """Reads the .xml content of the .ork file, which is usually compressed.

    Parameters
    ----------
    ork_path : Path
        The path to the .ork file. It can be a zip archive with a "rocket.ork"
        file inside or the .xml file itself.

    Returns
    -------
    str
        The .xml content.
    """
    if is_zipfile(ork_path):
        with ZipFile(ork_path) as archive:
            content = archive.read("rocket.ork")
        logger.info('Successfully read rocket.ork from "%s"', ork_path.as_posix())
    else:
        content = ork_path.read_bytes()
    return content.decode("utf-8")


def parse_ork_file(ork_path: Path):
    """Parses the .ork file and returns BeautifulSoup and a list of datapoints.

    Parameters
    ----------
    ork_path : Path
        The path to the .ork file.

    Returns
    -------
    BeautifulSoup
        The BeautifulSoup object.
    """
    try:
        bs = BeautifulSoup(read_ork_file(ork_path), features="xml")
        # Use only the first databranch to avoid mixing data from
        # different simulation branches (e.g. recovery events)
        first_branch = bs.find("databranch")
        datapoints = first_branch.find_all("datapoint") if first_branch else []
        logger.info(
            "Successfully parsed .ork file at '%s' with %d datapoints",
            ork_path.as_posix(),
            len(datapoints),
        )
        return bs, datapoints
    except UnicodeDecodeError as exc:
        error_msg = (
            "The .ork file is not in UTF-8. "
            + "Please open the .ork file in a text editor and save it as UTF-8."
        )
        logger.error(error_msg)
        raise ValueError(error_msg) from exc
    except Exception as e:
        logger.error("Error while parsing the file '%s': %s", ork_path.as_posix(), e)
        raise


def find_simulation(bs):
    """Finds the simulation that has the data used in the extraction.

    Simulations that were never run have no "databranch", so the first one in the
    file is not always the right one.

    Parameters
    ----------
    bs : BeautifulSoup
        The BeautifulSoup object of the .ork file.

    Returns
    -------
    Tag
        The "simulation" tag, or the given object if there is none.
    """
    branch = bs.find("databranch")
    simulation = branch.find_parent("simulation") if branch else None
    return simulation or bs.find("simulation") or bs


def _dict_to_string(dictionary, indent=0):
    """Converts a dictionary to a string.

    Parameters
    ----------
    dictionary : dict
        Dictionary to be converted.
    indent : int, optional
        Indentation level, by default 0.

    Returns
    -------
    str
        String representation of the dictionary.

    Examples
    --------
    >>> from rocketserializer._helpers import _dict_to_string
    >>> _dict_to_string({"a": 1, "b": {"c": 2}})
    " a: 1\n b: \n     c: 2\n"
    """
    string = ""
    for key, value in dictionary.items():
        string += " " * indent + str(key) + ": "
        if isinstance(value, dict):
            string += "\n" + _dict_to_string(value, indent + 4)
        else:
            string += str(value) + "\n"
    return string


# if __name__ == "__main__":
#     import doctest

#     doctest.testmod()
