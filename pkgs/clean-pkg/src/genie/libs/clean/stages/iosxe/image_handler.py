"""IOSXE: Image Handler Class"""

import yaml

from genie.libs.clean.stages.image_handler import BaseImageHandler

from pyats.utils.schemaengine import Schema, ListOf, Optional


class ImageLoader(object):

    EXPECTED_IMAGE_STRUCTURE_MSG = """\
Expected one of the following structures for 'images' in the clean yaml

Other images are optional other files, in structure #1 other files are not supported because there is no way to distinguish them from optional packages

Structure #1
------------
images:
- /path/to/image.bin
- /path/to/smu.bin
- /path/to/optional_package1
- /path/to/optional_package2

Structure #2
------------
images:
  image:
  - /path/to/image.bin
  smu: <<< optional
  - /path/to/smu.bin
  packages:   <<< optional
  - /path/to/optional_package1
  - /path/to/optional_package2
  other:   <<< optional
  - /path/to/other/images.bin

Structure #3
------------
images:
  image:
    file:
    - /path/to/image.bin
  smu:  <<< optional
    file:
    - /path/to/smu.bin
  packages:  <<< optional
    file:
    - /path/to/optional_package1
    - /path/to/optional_package2
  other:  <<< optional
    file:
    - /path/to/other/images.bin

But got the following structure
-------------------------------
{}"""

    def load(self, images):
        if (
            not self.valid_structure_1(images)
            and not self.valid_structure_2(images)
            and not self.valid_structure_3(images)
        ):

            raise Exception(
                self.EXPECTED_IMAGE_STRUCTURE_MSG.format(yaml.dump({"images": images}))
            )

        BaseImageHandler.normalize_image_roles(self, ('image', 'smu', 'packages', 'other'))

    def valid_structure_1(self, images):

        schema = ListOf(str)
        smus = []
        packages = []

        try:
            Schema(schema).validate(images)
        except Exception:
            return False

        if len(images) == 1:
            if "smu" in images[0]:
                setattr(self, "smu", images)
            else:
                setattr(self, "image", images)
            return True
        if len(images) >= 2:
            setattr(self, "image", images[:1])

            for image in images[1:]:

                if "smu" in image:
                    smus.append(image)
                    setattr(self, "smu", smus)
                    continue

                packages.append(image)
                setattr(self, "packages", packages)

            return True
        else:
            return False

    def valid_structure_2(self, images):

        schema = {
            "image": ListOf(str),
            Optional("smu"): ListOf(str),
            Optional("packages"): ListOf(str),
            Optional("other"): ListOf(str),
        }

        try:
            Schema(schema).validate(images)
        except Exception:
            return False

        if len(images["image"]) != 1:
            return False
        else:
            setattr(self, "image", images["image"])

        if "smu" in images:
            setattr(self, "smu", images["smu"])

        if "packages" in images:
            setattr(self, "packages", images["packages"])

        setattr(self, "other", images.get("other", []))

        return True

    def valid_structure_3(self, images):

        schema = {
            "image": {"file": ListOf(str)},
            Optional("smu"): {"file": ListOf(str)},
            Optional("packages"): {"file": ListOf(str)},
            Optional("other"): {"file": ListOf(str)},
        }

        try:
            Schema(schema).validate(images)
        except Exception:
            return False

        if len(images["image"]["file"]) != 1:
            return False
        else:
            setattr(self, "image", images["image"]["file"])

        if "smu" in images:
            setattr(self, "smu", images["smu"]["file"])

        if "packages" in images:
            setattr(self, "packages", images["packages"]["file"])

        setattr(self, "other", images.get("other", {}).get("file", []))

        return True


class ImageHandler(BaseImageHandler, ImageLoader):

    def __init__(self, device, images, *args, **kwargs):

        # Set default
        self.image = []
        self.smu = []
        self.packages = []
        self.other = []

        # Check if images is one of the valid structures and
        # load into a consolidated structure
        ImageLoader.load(self, images)

        # Temp workaround for XPRESSO
        self.image = [self.image[0].replace("file://", "")] if self.image else []

        if hasattr(self, "smu"):
            self.smu = [x.replace("file://", "") for x in self.smu]

        if hasattr(self, "packages"):
            self.packages = [x.replace("file://", "") for x in self.packages]

        if hasattr(self, "other"):
            self.other = [x.replace("file://", "") for x in self.other]

        self.original_image = [self.image[0].replace("file://", "")] if self.image else []

        super().__init__(device, *args, **kwargs)

    def update_image_references(self, section):
        # section.parameters['image_mapping'] shall be saved in any
        # stage that modifies the image name/path
        if "image_mapping" in section.parameters:

            for index, image in enumerate(self.image):
                # change the saved image to the new image name/path
                self.image[index] = section.parameters["image_mapping"].get(
                    image, image
                )

            for index, smu in enumerate(self.smu):
                # change the saved smu image to the new smu image name/path
                self.smu[index] = section.parameters["image_mapping"].get(smu, smu)

            for index, package in enumerate(self.packages):
                # change the saved package to the new package name/path
                self.packages[index] = section.parameters["image_mapping"].get(
                    package, package
                )

            if hasattr(self, "other"):
                for index, image in enumerate(self.other):
                    self.other[index] = section.parameters["image_mapping"].get(
                        image, self.other[index]
                    )

    def update_tftp_boot(self, number=""):
        """Fill the TFTP boot image, preserving configured values unless overriding."""
        tftp_boot = self.device.clean.setdefault("tftp_boot" + number, {})
        self._update_image_value(tftp_boot, "image", self.image)

    def update_rommon_boot(self, number=""):
        """Fill the ROMMON boot image, preserving configured values unless overriding."""
        rommon_boot = self.device.clean.setdefault("rommon_boot" + number, {})
        self._update_image_value(rommon_boot, "image", self.image)

    def _update_image_value(self, section, key, value):
        """Set the image value when overriding or when it is unset.

        With overrides disabled, missing keys, ``None``, and empty strings are
        treated as unset; other configured values are preserved.
        """
        if self.override_stage_images or section.get(key) in (None, ""):
            section[key] = value

    def update_copy_to_linux(self, number=""):
        """Fill copy-to-Linux files, preserving configured values unless overriding."""

        origin = self.device.clean.setdefault("copy_to_linux" + number, {}).setdefault(
            "origin", {}
        )

        self._update_image_value(
            origin, "files", self.image + self.smu + self.packages + self.other
        )

    def update_copy_to_device(self, number=""):
        """Fill copy-to-device files, preserving configured values unless overriding."""

        origin = self.device.clean.setdefault("copy_to_device" + number, {}).setdefault(
            "origin", {}
        )

        # by checking if 'override_stage_images' is set and whether 'copy_to_linux'
        # was previously executed. It modifies the 'origin' dict accordingly.
        if self.override_stage_images or origin.get("files") is None:
            if "copy_to_linux" in self.history and self.image:
                copy_to_linux = self.device.clean.get("copy_to_linux", {})
                directory = copy_to_linux.get("destination", {}).get("directory")
                if directory:
                    if not directory.endswith("/"):
                        directory += "/"
                    new_image_location = [
                        f"{directory}{self.image[0].split('/')[-1]}"
                    ]
                    origin.update(
                        {"files": new_image_location + self.smu + self.packages + self.other}
                    )
                else:
                    origin.update({"files": self.image + self.smu + self.packages + self.other})
            else:
                origin.update({"files": self.image + self.smu + self.packages + self.other})
        else:
            self._update_image_value(
                origin, "files", self.image + self.smu + self.packages + self.other
            )

    def update_change_boot_variable(self, number=""):
        """Fill boot-variable images, preserving configured values unless overriding."""

        change_boot_variable = self.device.clean.setdefault(
            "change_boot_variable" + number, {}
        )
        self._update_image_value(change_boot_variable, "images", self.image)

    def update_expand_image(self, number=""):
        """Fill the expand-image value, preserving it unless unset or overridden."""

        expand_image = self.device.clean.setdefault("expand_image" + number, {})
        self._update_image_value(expand_image, "image", self.image)

    def update_verify_running_image(self, number=""):
        """Fill verification images, preserving configured values unless overriding."""
        verify_running_image = self.device.clean.setdefault(
            "verify_running_image" + number, {}
        )

        if verify_running_image.get("verify_md5"):
            self._update_image_value(verify_running_image, "images", self.original_image)
        else:
            self._update_image_value(verify_running_image, "images", self.image)

    def update_install_image(self, number=""):
        """Fill install images, preserving configured values unless overriding."""

        install_image = self.device.clean.setdefault("install_image" + number, {})
        self._update_image_value(install_image, "images", self.image)

    def update_install_smu(self, number=""):
        """Fill SMU images, preserving configured values unless overriding."""

        install_smu = self.device.clean.setdefault("install_smu" + number, {})
        self._update_image_value(install_smu, "images", self.smu)

    def update_install_packages(self, number=""):
        """Fill package images, preserving configured values unless overriding."""

        install_packages = self.device.clean.setdefault("install_packages" + number, {})
        self._update_image_value(install_packages, "packages", self.packages)

    def update_reload(self, number=""):
        """Set the reload image after copying it to the device.

        Only updates image info if `copy_to_device` stage was executed.
        """
        if "copy_to_device" in self.history and self.image:
            reload_service_args = self.device.clean.setdefault(
                "reload" + number, {}
            ).setdefault("reload_service_args", {})
            reload_service_args["image"] = self.image[0]

    def update_install_remove_inactive(self, number=""):
        """Fill cleanup-stage images, preserving configured values unless overriding."""
        install_remove_inactive = self.device.clean.setdefault(
            "install_remove_inactive" + number, {}
        )
        self._update_image_value(install_remove_inactive, "images", self.image)
