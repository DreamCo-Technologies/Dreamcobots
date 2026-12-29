"""Local Hollywood Studio extensions for Buddy Media Foundry."""


class ExportUnavailable(RuntimeError):
    """A catalog request has no local exporter for the requested deliverable."""

    def __init__(self, studio, capability_id, output_format):
        self.studio = studio
        self.capability_id = capability_id
        self.output_format = output_format
        super().__init__(f"{studio} #{capability_id} cannot export {output_format}")
