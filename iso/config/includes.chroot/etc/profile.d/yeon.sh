# The Yeon login screen, once per login and only for people.
case $- in
    *i*) [ -t 1 ] && [ -x /usr/bin/yeon ] && /usr/bin/yeon welcome ;;
esac
