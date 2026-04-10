class SengladeLightsError(Exception):
    pass


class DependencyMissingError(SengladeLightsError):
    pass


class MeshCtlError(SengladeLightsError):
    pass


class ConfigError(SengladeLightsError):
    pass

