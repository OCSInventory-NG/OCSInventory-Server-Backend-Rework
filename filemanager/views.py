from permission.permissions import DefaultModelPermissions
from rest_framework import viewsets

from .models import FileManager
from .serializers import FileManagerSerializer


class FileManagerViewSet(viewsets.ModelViewSet):
    """
    Viewset for the FileManager model.

    Requires the regular model permissions: uploaded files belong to
    deployment packages and other console content, so any authenticated
    user must not be able to list, upload or delete them.
    """

    queryset = FileManager.objects.all()
    serializer_class = FileManagerSerializer
    permission_classes = [DefaultModelPermissions]
