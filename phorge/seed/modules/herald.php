<?php

/**
 * Herald rules, created in data file order so the H numbers follow it.
 *
 * Phorge has no Conduit method that creates a rule - `herald.rule.search`
 * reads them and nothing writes them - so this does what the web UI's rule
 * editor does on save: it builds the conditions and actions, lets the
 * content type's adapter normalize them, and applies the same three
 * transactions through HeraldRuleEditor. Every class used here is in
 * Phabricator as Phacility left it and in every Phorge release, so the
 * module runs on all of them, including the ones that cannot list a rule.
 *
 * A record names users, projects and other rules, and the module turns them
 * into the PHIDs Herald stores:
 *
 *   {"field": ..., "condition": ..., "value": "text"}        as written
 *   {"field": ..., "condition": ..., "users": [...]}         a list of PHIDs
 *   {"field": ..., "condition": ..., "projects": [...]}      a list of PHIDs
 *   {"field": "rule", "condition": ..., "rule": "name"}      one rule's PHID
 *   {"action": ..., "users": [...], "projects": [...]}       a list of PHIDs
 *   {"action": ..., "value": "4"}                            as written
 *   {"action": ...}                                          no target
 *
 * Between them the records cover each shape a value or a target takes, both
 * states and all three rule types. A personal rule is created by its author,
 * and an object rule hangs off the repository whose callsign is "object".
 *
 * The rules are live, so they are written never to fire on the sample data
 * or on what the tests create: every one of them asks for a marker in a
 * title or a message that nothing here writes, or is disabled.
 */
final class PhabfiveHeraldSeedModule extends PhabfiveSeedModule {

  public function getKey() {
    return 'herald';
  }

  public function getDependencies() {
    return array('auth', 'users', 'teams', 'repositories');
  }

  public function seed() {
    $existing = $this->loadRules();

    foreach ($this->loadData() as $record) {
      if (isset($existing[$record['name']])) {
        continue;
      }

      $rule = $this->createRule($record, $existing);
      $existing[$record['name']] = $rule;

      $this->log(pht(
        'Created H%d "%s", %s%s.',
        $rule->getID(),
        $record['name'],
        $record['type'],
        idx($record, 'disabled') ? pht(', disabled') : ''));
    }
  }

  private function loadRules() {
    $rules = id(new HeraldRuleQuery())
      ->setViewer(PhabricatorUser::getOmnipotentUser())
      ->execute();
    return mpull($rules, null, 'getName');
  }

  private function createRule(array $record, array $existing) {
    $actor = isset($record['author'])
      ? $this->requireUser($record['author'])
      : $this->getActor();

    $adapter = HeraldAdapter::getAdapterForContentType($record['content']);

    $rule = id(new HeraldRule())
      ->setAuthorPHID($actor->getPHID())
      ->setContentType($record['content'])
      ->setRuleType($record['type'])
      ->setMustMatchAll(1);
    $rule->setConfigVersion(id(new HeraldRule())->getConfigVersion());
    $rule->attachConditions(array());
    $rule->attachActions(array());

    if (isset($record['object'])) {
      $rule->setTriggerObjectPHID(
        $this->requireRepository($record['object'])->getPHID());
    }

    $conditions = array();
    foreach ($record['conditions'] as $spec) {
      $condition = id(new HeraldCondition())
        ->setFieldName($spec['field'])
        ->setFieldCondition($spec['condition'])
        ->setValue($this->getConditionValue($spec, $existing));
      $adapter->willSaveCondition($condition);
      $conditions[] = $condition;
    }

    $actions = array();
    foreach ($record['actions'] as $spec) {
      $action = id(new HeraldActionRecord())
        ->setAction($spec['action'])
        ->setTarget($this->getActionTarget($spec));
      $adapter->willSaveAction($rule, $action);
      $actions[] = $action;
    }

    $state = id(new HeraldRuleSerializer())->serializeRuleComponents(
      $record['match'] == 'all',
      $conditions,
      $actions,
      $record['repeat']);

    $xactions = array();
    $xactions[] = id(new HeraldRuleTransaction())
      ->setTransactionType(PhabricatorTransactions::TYPE_CREATE);
    $xactions[] = id(new HeraldRuleTransaction())
      ->setTransactionType(HeraldRuleEditTransaction::TRANSACTIONTYPE)
      ->setNewValue($state);
    $xactions[] = id(new HeraldRuleTransaction())
      ->setTransactionType(HeraldRuleNameTransaction::TRANSACTIONTYPE)
      ->setNewValue($record['name']);
    if (idx($record, 'disabled')) {
      $xactions[] = id(new HeraldRuleTransaction())
        ->setTransactionType(HeraldRuleDisableTransaction::TRANSACTIONTYPE)
        ->setNewValue(true);
    }

    $this->applyTransactions(new HeraldRuleEditor(), $rule, $xactions, $actor);

    return $rule;
  }

  /**
   * What the rule editor stores for a condition: the text as typed, one
   * rule's PHID, or a plain list of PHIDs.
   */
  private function getConditionValue(array $spec, array $existing) {
    if (isset($spec['rule'])) {
      $rule = idx($existing, $spec['rule']);
      if (!$rule) {
        throw new Exception(pht(
          'Seed module "%s" refers to rule "%s", which is not above it in '.
          'the data file.',
          $this->getKey(),
          $spec['rule']));
      }
      return $rule->getPHID();
    }

    $phids = $this->getPHIDs($spec);
    if ($phids) {
      return $phids;
    }

    return idx($spec, 'value');
  }

  /**
   * What the rule editor submits for an action. A list of PHIDs arrives from
   * its tokenizer as a map keyed by PHID, which the action's
   * willSaveActionValue() then reduces to the keys.
   */
  private function getActionTarget(array $spec) {
    $phids = $this->getPHIDs($spec);
    if ($phids) {
      return array_fuse($phids);
    }

    return idx($spec, 'value');
  }

  private function getPHIDs(array $spec) {
    $phids = array();
    foreach (idx($spec, 'projects', array()) as $name) {
      $phids[] = $this->requireProject($name)->getPHID();
    }
    foreach (idx($spec, 'users', array()) as $username) {
      $phids[] = $this->requireUser($username)->getPHID();
    }
    return $phids;
  }

  private function requireRepository($callsign) {
    $repository = id(new PhabricatorRepositoryQuery())
      ->setViewer(PhabricatorUser::getOmnipotentUser())
      ->withCallsigns(array($callsign))
      ->executeOne();
    if (!$repository) {
      throw new Exception(pht(
        'Seed module "%s" refers to repository "%s", which does not exist.',
        $this->getKey(),
        $callsign));
    }
    return $repository;
  }

}
