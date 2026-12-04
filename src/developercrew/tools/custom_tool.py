# The crew's CrewAI tools, by the class names config/tools.yaml binds. crewkit skips a binding whose
# class is not here; DockerLocalTool, BoardReadTool, BoxCleanupTool and SecretsStoreTool, by crewai_note.
from developercrew.tools.files import ListDirectoryTool, ReadFileTool, WriteFileTool
from developercrew.tools.local import (CodeCatalogTool, GitLocalTool, ProfileCommandTool,
                                             QualityGatesTool, SecondOpinionTool)
from developercrew.tools.web import GitHubReadTool, NpmRegistryReadTool

TOOLS = {cls.__name__: cls for cls in (
    ReadFileTool, ListDirectoryTool, WriteFileTool,
    GitLocalTool, ProfileCommandTool, QualityGatesTool, SecondOpinionTool, CodeCatalogTool,
    GitHubReadTool, NpmRegistryReadTool)}
