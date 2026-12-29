.. _parsley-documentation:

One dataclass. Every input.
===========================

**Define your configuration once.** Combine defaults, YAML, command-line arguments
and Python overrides. Parsley returns your ordinary dataclass, with types and
nested settings intact.

.. raw:: html

   <div class="hero-actions">
     <a class="primary-action" href="docs/getting_started.html">Get started <span aria-hidden="true">→</span></a>
     <a href="docs/api.html">Browse the API</a>
     <span>Python 3.14+ · Parsley 0.5.0</span>
   </div>

.. _which-value-wins:

Which value wins?
-----------------

A report has a default row limit of **10**. A YAML file asks for **20**.
The command line asks for **0**. Change an input and follow the result.
Later sources override earlier ones:

.. raw:: html

   <ol class="source-flow" aria-label="Increasing precedence: defaults, YAML, CLI, Python overrides">
     <li>Defaults</li><li>YAML</li><li>CLI</li><li>Python overrides</li>
   </ol>

.. raw:: html
   :file: docs/_includes/precedence.html

Run it yourself
---------------

.. code-block:: bash

   python -m pip install "parsley-coco==0.5.0"

The distribution is ``parsley-coco``; the import is ``parsley``.
:doc:`The report tutorial <docs/tutorial>` supplies the complete Python and YAML files
behind this demo. You can run them, change a nested field, and ask Parsley where
its value came from.

Choose your next step
---------------------

.. raw:: html

   <div class="learning-grid">
     <a href="docs/getting_started.html"><strong>New to Parsley?</strong><span>Install it and run your first dataclass configuration.</span></a>
     <a href="docs/recipes.html"><strong>Have a specific task?</strong><span>Find presets, argparse integration, unions and null values.</span></a>
     <a href="docs/configuration_inspection.html"><strong>Unexpected value?</strong><span>Inspect origins, overwritten inputs and safe diagnostics.</span></a>
     <a href="docs/concepts.html"><strong>Choosing a library?</strong><span>Understand when a dataclass or argparse is enough.</span></a>
   </div>

About this version
------------------

These tutorials work with **0.5.0**. ``latest`` follows the development branch,
including documentation improvements. `stable <https://parsley-coco.readthedocs.io/en/stable/>`_
is the documentation preserved at the released tag. :doc:`Release notes <docs/release_050>`
explain compatibility changes.

.. toctree::
   :caption: Learn
   :maxdepth: 1
   :hidden:

   docs/getting_started
   docs/tutorial

.. toctree::
   :caption: Solve a problem
   :maxdepth: 1
   :hidden:

   docs/recipes
   docs/configuration_inspection
   docs/chipiron_case_study

.. toctree::
   :caption: Understand
   :maxdepth: 1
   :hidden:

   docs/concepts
   docs/input_resolution

.. toctree::
   :caption: Reference
   :maxdepth: 1
   :hidden:

   docs/api
   docs/release_050
   docs/release_040

.. toctree::
   :caption: Contribute
   :maxdepth: 1
   :hidden:

   docs/README
   docs/ecosystem
   docs/history
