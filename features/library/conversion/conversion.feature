Feature: Conversion of volumetric and segmentation data
  As a scientist with programming experience working with volumetric data
  I want to convert the data between different formats using provided pipeline
  So that I can use the data in some other application regardless of their
  original format.

  Scenario: Converting a volume from MRC to BinaryCIF
    Given a valid MRC volume file
    When I convert the volume to BinaryCIF
    Then a valid BinaryCIF volume is produced
    And the resulting volume contains the same data
