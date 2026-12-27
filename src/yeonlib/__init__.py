"""Yeon OS command line tools."""

# The only place for the version. The boot menu and /etc/os-release get it from
# here when the ISO is built.
__version__ = "0.1"
__codename__ = "Saari"
FULL_NAME = "Yeon OS %s (%s)" % (__version__, __codename__)
